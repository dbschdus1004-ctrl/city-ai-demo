import os
import re
import json
import math
from pathlib import Path
from datetime import datetime
import streamlit as st
from pypdf import PdfReader
from google import genai
from google.genai import types

# ---------------------------------------------------------
# 1. 페이지 기본 설정 및 커스텀 디자인 (인트라넷 + 우측 하단 챗봇 버튼)
# ---------------------------------------------------------
st.set_page_config(
    page_title="도시계획 준공성과품 AI 지식 플랫폼",
    page_icon="🏙️",
    layout="wide",
    initial_sidebar_state="expanded",
)

DB_FILE = Path("knowledge_db.json")
SAMPLE_DIR = Path.cwd() / "sample_projects"

st.markdown(
    """
    <style>
    /* 인트라넷 상단 헤더 */
    .intranet-header {
        background: linear-gradient(135deg, #0F172A 0%, #1E3A8A 60%, #1D4ED8 100%);
        padding: 22px 28px;
        border-radius: 14px;
        color: white;
        margin-bottom: 20px;
        box-shadow: 0 4px 16px rgba(15, 23, 42, 0.12);
    }
    .intranet-header h1 {
        margin: 0;
        font-size: 1.65rem;
        font-weight: 800;
        letter-spacing: -0.02em;
    }
    .intranet-header p {
        margin: 6px 0 0 0;
        font-size: 0.95rem;
        color: #CBD5E1;
    }
    /* KPI 카드 */
    .kpi-card {
        background: #FFFFFF;
        border: 1px solid #E2E8F0;
        border-radius: 12px;
        padding: 16px 20px;
        box-shadow: 0 2px 6px rgba(15, 23, 42, 0.04);
    }
    .kpi-label {
        font-size: 0.85rem;
        color: #64748B;
        font-weight: 600;
    }
    .kpi-value {
        font-size: 1.7rem;
        color: #0F172A;
        font-weight: 800;
        margin-top: 4px;
    }
    /* 우측 하단 플로팅 챗봇 버튼 */
    .st-key-floating_chat_btn {
        position: fixed !important;
        bottom: 28px !important;
        right: 28px !important;
        z-index: 9999 !important;
        width: auto !important;
    }
    .st-key-floating_chat_btn button {
        border-radius: 50px !important;
        padding: 14px 24px !important;
        background: linear-gradient(135deg, #1E3A8A, #2563EB) !important;
        color: #FFFFFF !important;
        font-weight: 700 !important;
        font-size: 1rem !important;
        box-shadow: 0 10px 25px rgba(37, 99, 235, 0.4) !important;
        border: 2px solid #FFFFFF !important;
        transition: transform 0.15s ease !important;
    }
    .st-key-floating_chat_btn button:hover {
        transform: translateY(-2px) !important;
        background: linear-gradient(135deg, #1D4ED8, #3B82F6) !important;
    }
    /* 챗봇 패널 헤더 */
    .chat-panel-header {
        background: #1E3A8A;
        color: white;
        padding: 12px 16px;
        border-radius: 12px 12px 0 0;
        font-weight: 700;
        font-size: 1.02rem;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

# ---------------------------------------------------------
# 2. 시연용 도시계획 가상 준공성과품 샘플 자동 생성 함수
# ---------------------------------------------------------
def create_sample_dataset(base_dir: Path):
    sample_files = {
        "01_강남그린밸리_도시개발사업/01_승인신청/01_개발계획_승인신청서_요약.txt": """[사업명] 강남그린밸리 도시개발사업 (면적: 485,000㎡, 계획인구: 12,000명)
[행정절차] 개발계획 승인신청

1. 도시계획 및 토지이용계획
- 주거용지 45.0%, 상업업무용지 15.0%, 공원녹지 25.0%, 도시기반시설용지 15.0%로 계획.
- 북측 구릉지 인접 구역은 단독·연립주택 배치, 남측 간선도로변은 복합상업용지 배치.

2. 교통처리계획
- 사업지 남측 국도 접속부에 왕복 4차로 주진입도로 신설.
- 단지 내부 순환도로 폭원 15~20m 확보.

3. 단지설계 및 정지계획
- 북측 구릉지 표고차(최대 28m) 극복을 위해 대규모 절토 및 높이 8m 계단식 콘크리트 옹벽 계획.

4. 에너지 및 환경계획
- 집단에너지(지역난방) 공급 협의 대상 지구.
- 하천변 완충녹지 폭원 10m 계획.""",

        "01_강남그린밸리_도시개발사업/02_관련부서_협의조치계획/01_환경_교통_에너지_협의조치계획.txt": """[사업명] 강남그린밸리 도시개발사업
[행정절차] 관련부서 협의의견 및 조치계획

1. 환경정책과 협의의견 (환경·단지설계 연계)
- 협의의견: 북측 구릉지 과도한 절토 및 높이 8m 콘크리트 옹벽은 생태축 단절과 경관 저해, 강우 시 비점오염원 유출을 유발하므로 정지계획 전면 재검토 필요.
- 조치계획: 지형 순응형 단지설계로 변경하여 전체 절토량 22% 축소. 콘크리트 옹벽 높이를 4m 이하로 낮추고 친환경 식생 보강토 옹벽 적용. 도로변 및 공원부에 저영향개발(LID) 침투도랑 및 식생수로 1,400m 설치 반영.

2. 교통정책과 협의의견 (교통 분야)
- 협의의견: 남측 주진입 교차로 첨두시 교통량 집중으로 서비스수준(LOS) F 등급 예상. 대기행렬 본선 유입 우려.
- 조치계획: 진입부 우회전 전용차로 1차로 추가 확보 및 가감속차로 길이를 기존 50m에서 80m로 연장. 교차로 신호주기 최적화 반영 결과 LOS D 등급으로 개선.

3. 에너지기후과 협의의견 (에너지 분야)
- 협의의견: 공공건축물 제로에너지건축물(ZEB) 5등급 이상 의무화 및 지구 전체 신재생에너지 공급비율 20% 이상 확보 방안 제시 필요.
- 조치계획: 공공청사·복합커뮤니티센터 지붕 태양광(450kW) 및 지열 히트펌프 시스템 도입, 공동주택 용지 신재생에너지 설치 지침 명문화로 총 공급비율 21.5% 달성.""",

        "01_강남그린밸리_도시개발사업/03_심의자료_및_조치계획/01_도시계획_교통심의_조치계획.txt": """[사업명] 강남그린밸리 도시개발사업
[행정절차] 도시계획위원회 및 교통영향평가 심의 조치계획

1. 도시계획위원회 심의 지적사항
- 지적내용: 공원녹지가 소규모로 분산 배치되어 주민 이용 효율이 낮고, 북측 구릉지~남측 하천 간 보행녹지축이 단절됨.
- 조치계획: 분산된 어린이공원 2개소를 중앙 근린공원으로 통합 재배치(면적 1.8ha 확보). 남북 관통 보행전용가로 폭원을 8m에서 12m로 확장하고 가로수 2열 식재로 생태·보행축 연결.

2. 교통영향평가 심의 지적사항
- 지적내용: 단지 내 초등학교 예정지 앞 통학차량 정차 공간 부족 및 주진입로 보차혼용에 따른 안전사고 위험.
- 조치계획: 학교 북측 부지 경계부에 전용 드롭오프존(Drop-off Zone, 길이 60m) 별도 구획, 고원식 횡단보도 3개소 및 스마트 횡단보도(바닥신호등) 설치 반영.""",

        "01_강남그린밸리_도시개발사업/04_최종보고서/01_준공종합보고서_핵심요약.txt": """[사업명] 강남그린밸리 도시개발사업
[행정절차] 최종보고서 (준공성과품 요약)

1. 최종 확정 지표
- 공원녹지율: 25.0% → 26.8% 상향 (중앙 근린공원 통합 및 완충녹지 확폭)
- 단지 절토량: 초기안 대비 22% 절감 (생태축 보전 및 토공 공사비 18억 원 절감 효과)
- 신재생에너지 공급비율: 21.5% (태양광 + 지열 + 지역난방 연계)
- 남측 주진입 교차로 서비스수준: LOS D 확보

2. 후속 프로젝트 실무 교훈 (Lesson Learned)
- 구릉지 포함 사업지는 승인신청 전 단지설계 초기 단계부터 환경(생태축·LID)과 경관(옹벽 높이 4m 이하) 기준을 동시 검토해야 협의 기간을 최소 2개월 단축할 수 있음.
- 학교 인접 도로에는 교통심의 전 드롭오프존과 고원식 횡단보도를 선제 반영하는 것이 필수적임.""",

        "02_서부역세권_지구단위계획/01_승인신청/01_지구단위계획_결정신청서.txt": """[사업명] 서부역세권 복합개발 지구단위계획 (면적: 192,000㎡)
[행정절차] 지구단위계획 결정 승인신청

1. 계획 목표
- 철도역 반경 500m 역세권 고밀 복합개발 유도 및 광역 대중교통 환승체계 구축.
- 기준용적률 250%, 허용용적률 320%, 상한용적률 최대 400% (공개공지, 공공보행통로, 친환경 건축물 인센티브 적용).

2. 교통 및 보행계획
- 역사 전면 광장 및 시내버스·광역버스 환승센터 연계.
- 역사와 인접 상업블록 간 지하 연결통로 1개소 계획.""",

        "02_서부역세권_지구단위계획/02_관련부서_협의조치계획/01_방재_에너지_협의조치계획.txt": """[사업명] 서부역세권 복합개발 지구단위계획
[행정절차] 관련부서 협의의견 및 조치계획

1. 치수방재과·단지설계 협의의견 (단지설계·방재 분야)
- 협의의견: 역세권 고밀개발로 불투수 면적이 85% 이상 증가함에 따라 집중호우 시 역사 저지대 침수 위험 높음.
- 조치계획: 역 광장 하부 및 공공용지 지하에 3,500톤 규모 우수저류조 신설을 단지설계에 반영. 보도 전 구간 투수성 블록 포장 적용.

2. 기후에너지과 협의의견 (에너지·환경 분야)
- 협의의견: 고밀 상업지역 열섬현상 완화 및 건물 에너지 절감 대책이 미흡함.
- 조치계획: 지구단위계획 시행지침에 건축물 옥상녹화율 30% 이상 의무화, 고반사 쿨루프(Cool Roof) 적용, 건물일체형 태양광(BIPV) 도입 시 용적률 인센티브 최대 15% 부여 조항 신설.""",

        "02_서부역세권_지구단위계획/03_심의자료_및_조치계획/01_공동위원회_심의조치계획.txt": """[사업명] 서부역세권 복합개발 지구단위계획
[행정절차] 도시·건축공동위원회 및 경관심의 조치계획

1. 도시·건축공동위원회 지적사항 (교통·도시계획 연계)
- 지적내용: 역 광장 전면 도로에 환승버스 정차 시 대기행렬이 간선도로 본선까지 밀려 극심한 정체 우려. 보행자 대기공간도 협소함.
- 조치계획: 전면 상업용지 건축한계선을 기존 3m에서 8m로 5m 추가 후퇴시켜 보행광장 확폭. 도로변 버스 베이(Bus Bay) 2면 확장 및 택시 승강장 분리 배치.

2. 경관심의 지적사항 (단지·건축 경관)
- 지적내용: 역세권 고층부(최고 35층) 배치로 인접 기존 저층 주거지 일조권 침해 및 가로 위압감 발생.
- 조치계획: 가로변 저층부(3층 이하) 개방형 필로티 도입으로 보행 개방감 확보. 북측 기존 주거지 인접 블록은 45도 사선 후퇴 및 최고높이 25층으로 단계적 스카이라인 하향 조정.""",

        "02_서부역세권_지구단위계획/04_최종보고서/01_지구단위계획_최종성과품_요약.txt": """[사업명] 서부역세권 복합개발 지구단위계획
[행정절차] 최종보고서 (준공성과품 요약)

1. 최종 결정 핵심 내용
- 상한용적률 인센티브 항목 중 에너지 분야(BIPV·ZEB) 가중치 확대(최대 15%)로 민간 참여 유도.
- 건축한계선 8m 후퇴 및 버스 베이 2면 확장으로 대중교통 환승 혼잡도 해소.
- 3,500톤 지하 우수저류조 및 투수포장 적용으로 50년 빈도 강우 대응력 확보.

2. 실무 참고 포인트
- 역세권 지구단위계획은 교통(환승·버스 베이), 도시계획(건축한계선·용적률 인센티브), 방재(우수저류조), 에너지(BIPV·열섬완화)가 맞물려 있으므로 심의 전 통합 체크리스트 검토가 필수적임.""",
    }

    for rel_path, content in sample_files.items():
        full_path = base_dir / rel_path
        full_path.parent.mkdir(parents=True, exist_ok=True)
        full_path.write_text(content.strip(), encoding="utf-8")

    return str(base_dir)


# ---------------------------------------------------------
# 3. 문서 파싱, 분야 태깅, 청킹, 임베딩 및 하이브리드 검색 로직
# ---------------------------------------------------------
DOMAIN_KEYWORDS = {
    "도시계획": ["도시계획", "토지이용", "용적률", "지구단위", "공원", "녹지", "건축한계선", "개발계획"],
    "교통": ["교통", "차로", "교차로", "LOS", "버스", "환승", "보행", "횡단보도", "드롭오프"],
    "환경": ["환경", "생태축", "비점오염", "LID", "녹화", "열섬", "하천", "완충녹지"],
    "단지설계": ["단지설계", "절토", "옹벽", "정지계획", "우수저류조", "투수", "표고차", "방재"],
    "에너지": ["에너지", "태양광", "지열", "ZEB", "제로에너지", "BIPV", "지역난방", "쿨루프"],
    "경관·건축": ["경관", "스카이라인", "필로티", "일조권", "사선", "고층"],
}


def detect_domains(text: str):
    found = []
    for domain, keywords in DOMAIN_KEYWORDS.items():
        if any(kw in text for kw in keywords):
            found.append(domain)
    return found if found else ["일반/공통"]


def extract_pages_from_file(file_path: Path):
    """PDF 또는 TXT/MD 파일에서 페이지별 텍스트 추출"""
    pages = []
    ext = file_path.suffix.lower()
    if ext == ".pdf":
        try:
            reader = PdfReader(str(file_path))
            for idx, page in enumerate(reader.pages, start=1):
                txt = (page.extract_text() or "").strip()
                if txt:
                    pages.append((idx, txt))
        except Exception as e:
            st.warning(f"PDF 읽기 건너뜀 ({file_path.name}): {e}")
    elif ext in [".txt", ".md"]:
        try:
            txt = file_path.read_text(encoding="utf-8").strip()
            if txt:
                pages.append((1, txt))
        except UnicodeDecodeError:
            try:
                txt = file_path.read_text(encoding="cp949").strip()
                if txt:
                    pages.append((1, txt))
            except Exception as e:
                st.warning(f"텍스트 읽기 건너뜀 ({file_path.name}): {e}")
    return pages


def chunk_text(text: str, chunk_size: int = 850, overlap: int = 150):
    if len(text) <= chunk_size:
        return [text]
    chunks = []
    start = 0
    while start < len(text):
        end = start + chunk_size
        chunks.append(text[start:end])
        if end >= len(text):
            break
        start = end - overlap
    return chunks


def get_embedding(client, text: str):
    try:
        res = client.models.embed_content(
            model="gemini-embedding-001",
            contents=text,
        )
        return list(res.embeddings[0].values)
    except Exception:
        return None


def cosine_similarity(vec1, vec2):
    if not vec1 or not vec2 or len(vec1) != len(vec2):
        return 0.0
    dot = sum(a * b for a, b in zip(vec1, vec2))
    norm1 = math.sqrt(sum(a * a for a in vec1))
    norm2 = math.sqrt(sum(b * b for b in vec2))
    if norm1 == 0 or norm2 == 0:
        return 0.0
    return dot / (norm1 * norm2)


def keyword_score(query: str, text: str):
    tokens = [t for t in re.findall(r"[가-힣a-zA-Z0-9]{2,}", query.lower())]
    if not tokens:
        return 0.0
    target = text.lower()
    hits = sum(1 for t in tokens if t in target)
    return hits / len(tokens)


def load_db():
    if DB_FILE.exists():
        try:
            return json.loads(DB_FILE.read_text(encoding="utf-8"))
        except Exception:
            return None
    return None


def save_db(data):
    DB_FILE.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")


def scan_and_learn_folder(folder_path: str, api_key: str):
    root = Path(folder_path.strip())
    if not root.exists() or not root.is_dir():
        return None, "입력하신 폴더 경로를 찾을 수 없습니다. 경로를 다시 확인해 주세요."

    supported_files = [
        p for p in root.rglob("*")
        if p.is_file() and p.suffix.lower() in [".pdf", ".txt", ".md"]
    ]
    if not supported_files:
        return None, "해당 폴더 안에 학습할 PDF 또는 TXT 파일이 없습니다."

    client = genai.Client(api_key=api_key) if api_key else None
    chunks = []
    docs_summary = []

    progress = st.progress(0, text="폴더 스캔 및 문서 분석 중...")
    total = len(supported_files)
    embedding_enabled = True

    for idx, fpath in enumerate(supported_files, start=1):
        rel_parts = fpath.relative_to(root).parts
        if len(rel_parts) >= 3:
            project_name = rel_parts[0]
            stage_name = rel_parts[1]
            file_name = rel_parts[-1]
        elif len(rel_parts) == 2:
            project_name = rel_parts[0]
            stage_name = "기타/공통"
            file_name = rel_parts[1]
        else:
            project_name = root.name
            stage_name = "기타/공통"
            file_name = rel_parts[0]

        progress.progress(idx / total, text=f"학습 중 ({idx}/{total}): {project_name} / {file_name}")
        pages = extract_pages_from_file(fpath)
        if not pages:
            continue

        full_text = "\n".join(p[1] for p in pages)
        domains = detect_domains(full_text)

        docs_summary.append({
            "프로젝트명": project_name,
            "행정절차": stage_name,
            "파일명": file_name,
            "포함 분야": ", ".join(domains),
            "페이지수": len(pages),
        })

        for page_num, page_text in pages:
            for c_idx, c_text in enumerate(chunk_text(page_text), start=1):
                rich_text = (
                    f"[프로젝트: {project_name} | 행정절차: {stage_name} | "
                    f"파일: {file_name} | {page_num}p]\n{c_text}"
                )
                emb = None
                if client and embedding_enabled:
                    emb = get_embedding(client, rich_text)
                    if emb is None:
                        embedding_enabled = False  # 임베딩 실패 시 키워드 하이브리드 모드로 자동 전환

                chunks.append({
                    "project": project_name,
                    "stage": stage_name,
                    "filename": file_name,
                    "page": page_num,
                    "chunk_idx": c_idx,
                    "domains": domains,
                    "text": c_text,
                    "embedding": emb,
                })

    progress.empty()

    db_data = {
        "root_path": str(root),
        "updated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "embedding_mode": embedding_enabled and bool(client),
        "docs_summary": docs_summary,
        "chunks": chunks,
    }
    save_db(db_data)
    return db_data, f"총 {len(docs_summary)}개 문서 ({len(chunks)}개 지식 조각) 학습을 완료했습니다!"


def retrieve_relevant_chunks(db_data, query: str, api_key: str, selected_project="전체", selected_stage="전체", top_k=6):
    candidates = db_data.get("chunks", [])
    if selected_project != "전체":
        candidates = [c for c in candidates if c["project"] == selected_project]
    if selected_stage != "전체":
        candidates = [c for c in candidates if c["stage"] == selected_stage]

    if not candidates:
        return []

    query_emb = None
    if api_key and any(c.get("embedding") for c in candidates):
        client = genai.Client(api_key=api_key)
        query_emb = get_embedding(client, query)

    scored = []
    for c in candidates:
        meta_text = f"{c['project']} {c['stage']} {c['filename']} {' '.join(c['domains'])} {c['text']}"
        kw = keyword_score(query, meta_text)
        sim = cosine_similarity(query_emb, c.get("embedding")) if (query_emb and c.get("embedding")) else 0.0
        final_score = (sim * 0.75 + kw * 0.25) if query_emb else kw
        scored.append((final_score, c))

    scored.sort(key=lambda x: x[0], reverse=True)
    return [item[1] for item in scored[:top_k]]


def ask_urban_planning_ai(query: str, retrieved_chunks, api_key: str, model_name: str):
    if not api_key:
        return "⚠️ 왼쪽 사이드바에 **Gemini API 키**를 먼저 입력해 주세요."

    context_blocks = []
    for i, c in enumerate(retrieved_chunks, start=1):
        context_blocks.append(
            f"[근거 {i}] 프로젝트: {c['project']} | 행정절차: {c['stage']} | 파일: {c['filename']} ({c['page']}p)\n"
            f"내용:\n{c['text']}"
        )
    context_str = "\n\n---\n\n".join(context_blocks)

    system_prompt = """당신은 도시계획, 교통, 환경, 단지설계, 에너지, 경관 분야를 아우르는 수석 엔지니어이자 사내 준공성과품 지식 플랫폼 AI 전문가입니다.

[답변 원칙]
1. 반드시 아래 제공된 [학습된 사내 준공성과품 근거]를 최우선으로 바탕으로 답변하세요. 근거에 없는 수치를 지어내지 마세요.
2. 답변할 때는 단순히 파일 내용만 나열하지 말고, **도시계획·교통·환경·단지설계·에너지 등 관련 분야 간의 연계성**을 전문가 관점에서 연결해 설명하세요.
3. 행정절차의 흐름(승인신청 → 관련부서 협의조치 → 심의조치 → 최종보고서)이 드러나도록 구조화해 답변하세요.
4. 핵심 근거마다 반드시 `[프로젝트명 / 행정절차 / 파일명 (페이지)]` 형태의 출처를 명시하세요.
5. 마지막에는 실무자가 신규 프로젝트에 바로 적용할 수 있는 **'실무 적용 포인트(체크리스트)'**를 2~3줄로 제안해 주세요."""

    user_prompt = f"""[학습된 사내 준공성과품 근거]
{context_str}

[실무자 질문]
{query}

위 근거를 바탕으로 도시계획 및 각 전문분야 통합 관점에서 명확하고 실무적으로 답변해 주세요."""

    try:
        client = genai.Client(api_key=api_key)
        response = client.models.generate_content(
            model=model_name,
            contents=user_prompt,
            config=types.GenerateContentConfig(
                system_instruction=system_prompt,
                temperature=0.2,
            ),
        )
        return response.text
    except Exception as e:
        return f"❌ AI 응답 생성 중 오류가 발생했습니다: {e}\n(API 키가 올바른지 또는 인터넷 연결을 확인해 주세요.)"


# ---------------------------------------------------------
# 4. 세션 상태 초기화
# ---------------------------------------------------------
if "db_data" not in st.session_state:
    st.session_state.db_data = load_db()
if "chat_open" not in st.session_state:
    st.session_state.chat_open = False
if "messages" not in st.session_state:
    st.session_state.messages = [
        {
            "role": "assistant",
            "content": "안녕하세요! **도시계획·다분야 준공성과품 AI 전문가**입니다. 🏙️\n학습된 프로젝트 성과품(승인신청, 협의조치, 심의조치, 최종보고서)을 바탕으로 궁금하신 사항을 질문해 주세요.",
            "sources": [],
        }
    ]
if "folder_path" not in st.session_state:
    default_path = st.session_state.db_data["root_path"] if st.session_state.db_data else str(SAMPLE_DIR)
    st.session_state.folder_path = default_path
if "pending_question" not in st.session_state:
    st.session_state.pending_question = None


# ---------------------------------------------------------
# 5. 왼쪽 사이드바 (API 키 설정 + 폴더 경로 학습 관리)
# ---------------------------------------------------------
with st.sidebar:
    st.markdown("### ⚙️ AI 지식 플랫폼 관리자 설정")
    default_key = st.secrets.get("GEMINI_API_KEY", "") if hasattr(st, "secrets") else ""
    api_key = st.text_input(
        "🔑 Gemini API 키 입력",
        value=default_key,
        type="password",
        placeholder="발급받은 API 키를 붙여넣으세요",
        help="Google AI Studio에서 발급받은 API 키를 입력합니다.",
    )
    model_name = st.selectbox(
    "🧠 사용할 AI 모델",
    ["gemini-3.5-flash-lite", "gemini-3.5-flash", "gemini-3.5-pro"],
    index=0,
    help="시연용으로는 속도가 빠른 gemini-3.5-flash-lite를 추천합니다.",
)
    

    st.divider()
    st.markdown("### 📂 준공성과품 폴더 학습")
    st.caption("구조: 최상위폴더 / 프로젝트명 / 행정절차 / 파일(PDF, TXT)")

    if st.button("✨ 시연용 샘플 성과품 폴더 자동 생성", use_container_width=True):
        created_path = create_sample_dataset(SAMPLE_DIR)
        st.session_state.folder_path = created_path
        st.success("샘플 프로젝트 2건(8개 문서)이 생성되었습니다!")

    folder_input = st.text_input(
        "📁 학습할 최상위 폴더 주소",
        value=st.session_state.folder_path,
        placeholder=r"예: C:\city_ai\sample_projects",
    )
    st.session_state.folder_path = folder_input

    if st.button("🔄 폴더 스캔 및 AI 학습 시작", type="primary", use_container_width=True):
        if not api_key:
            st.warning("API 키를 먼저 입력하면 더 정교한 의미 기반 학습(임베딩)이 적용됩니다. (키 없이도 폴더 스캔은 가능합니다.)")
        new_db, msg = scan_and_learn_folder(folder_input, api_key)
        if new_db:
            st.session_state.db_data = new_db
            st.success(msg)
            st.rerun()
        else:
            st.error(msg)

    if st.session_state.db_data:
        st.divider()
        st.caption(f"🕒 최근 학습 시각: {st.session_state.db_data['updated_at']}")
        mode_txt = "의미 벡터 + 키워드 하이브리드" if st.session_state.db_data.get("embedding_mode") else "키워드 + AI 문맥 분석"
        st.caption(f"⚡ 검색 엔진: {mode_txt}")


# ---------------------------------------------------------
# 6. 메인 화면 (사내 인트라넷 포털 + 우측 챗봇 대화창)
# ---------------------------------------------------------
st.markdown(
    """
    <div class="intranet-header">
        <h1>🏙️ 사내 준공성과품 AI 지식 플랫폼 (Intranet Prototype)</h1>
        <p>프로젝트별·행정절차별 준공성과품을 통합 학습하여 도시계획·교통·환경·단지·에너지 의사결정을 지원합니다.</p>
    </div>
    """,
    unsafe_allow_html=True,
)

# 챗봇 열림 여부에 따라 화면 분할
if st.session_state.chat_open:
    main_col, chat_col = st.columns([1.35, 1.0], gap="large")
else:
    main_col = st.container()
    chat_col = None

# ---- [좌측/전체] 사내 인트라넷 성과품 대시보드 ----
with main_col:
    db = st.session_state.db_data
    if not db or not db.get("docs_summary"):
        st.info(
            "👈 아직 학습된 준공성과품이 없습니다.\n\n"
            "**빠른 시작 방법:**\n"
            "1. 왼쪽 사이드바에 **Gemini API 키**를 입력합니다.\n"
            "2. **[✨ 시연용 샘플 성과품 폴더 자동 생성]** 버튼을 누릅니다. *(또는 본인 PC의 성과품 폴더 주소를 직접 입력)*\n"
            "3. **[🔄 폴더 스캔 및 AI 학습 시작]** 버튼을 누른 뒤, 우측 하단 **챗봇 버튼**을 클릭해 질문해 보세요!"
        )
    else:
        docs = db["docs_summary"]
        projects = sorted(list({d["프로젝트명"] for d in docs}))
        stages = sorted(list({d["행정절차"] for d in docs}))

        # KPI 요약 카드
        k1, k2, k3 = st.columns(3)
        with k1:
            st.markdown(
                f'<div class="kpi-card"><div class="kpi-label">등록 프로젝트</div>'
                f'<div class="kpi-value">{len(projects)}건</div></div>',
                unsafe_allow_html=True,
            )
        with k2:
            st.markdown(
                f'<div class="kpi-card"><div class="kpi-label">학습된 성과품 문서</div>'
                f'<div class="kpi-value">{len(docs)}건</div></div>',
                unsafe_allow_html=True,
            )
        with k3:
            st.markdown(
                f'<div class="kpi-card"><div class="kpi-label">구축된 지식 조각</div>'
                f'<div class="kpi-value">{len(db["chunks"])}개</div></div>',
                unsafe_allow_html=True,
            )

        st.markdown("#### 📊 인트라넷 등록 성과품 현황")
        f1, f2 = st.columns(2)
        with f1:
            filter_proj = st.selectbox("프로젝트 필터", ["전체"] + projects, key="filter_proj")
        with f2:
            filter_stage = st.selectbox("행정절차 필터", ["전체"] + stages, key="filter_stage")

        filtered_docs = [
            d for d in docs
            if (filter_proj == "전체" or d["프로젝트명"] == filter_proj)
            and (filter_stage == "전체" or d["행정절차"] == filter_stage)
        ]
        st.dataframe(filtered_docs, use_container_width=True, hide_index=True)

        # 문서 원문 미리보기
        with st.expander("📄 학습된 문서 원문 미리보기 (인트라넷 열람)"):
            if filtered_docs:
                doc_labels = [f"{d['프로젝트명']} > {d['행정절차']} > {d['파일명']}" for d in filtered_docs]
                chosen_label = st.selectbox("열람할 문서를 선택하세요", doc_labels)
                chosen_doc = filtered_docs[doc_labels.index(chosen_label)]
                doc_chunks = [
                    c for c in db["chunks"]
                    if c["project"] == chosen_doc["프로젝트명"]
                    and c["stage"] == chosen_doc["행정절차"]
                    and c["filename"] == chosen_doc["파일명"]
                ]
                for c in doc_chunks[:3]:
                    st.caption(f"페이지 {c['page']}p")
                    st.text(c["text"])


# ---- [우측] 플로팅 버튼으로 열리는 AI 전문가 챗봇 대화창 ----
if chat_col is not None:
    with chat_col:
        st.markdown('<div class="chat-panel-header">💬 도시계획·다분야 AI 전문가 챗봇</div>', unsafe_allow_html=True)

        # 시연용 원클릭 추천 질문 버튼
        st.caption("💡 시연용 추천 질문 (클릭하면 바로 질문합니다)")
        p1, p2 = st.columns(2)
        with p1:
            if st.button("🚦 교통 심의 지적·조치 사례", use_container_width=True):
                st.session_state.pending_question = "과거 프로젝트에서 교통 협의 및 심의 시 지적된 주요 사항과 실제 조치계획 사례를 비교해 알려줘."
        with p2:
            if st.button("🌿 단지·환경·에너지 연계 사례", use_container_width=True):
                st.session_state.pending_question = "단지설계(절토·옹벽·우수)가 환경이나 에너지 협의의견과 연계되어 변경된 사례와 실무 교훈을 정리해 줘."

        if st.button("📋 신규 도시개발 심의 사전 체크리스트 작성", use_container_width=True):
            st.session_state.pending_question = "학습된 준공성과품을 바탕으로, 신규 프로젝트 승인신청부터 심의 통과까지 분야별(도시·교통·환경·단지·에너지) 사전 체크리스트를 작성해 줘."

        # 대화 기록 영역
        chat_box = st.container(height=420, border=True)
        with chat_box:
            for msg in st.session_state.messages:
                with st.chat_message(msg["role"]):
                    st.markdown(msg["content"])
                    if msg.get("sources"):
                        with st.expander(f"📚 참고한 원문 출처 ({len(msg['sources'])}건)"):
                            for s in msg["sources"]:
                                st.markdown(
                                    f"- **{s['project']}** > `{s['stage']}` > `{s['filename']}` ({s['page']}p)\n"
                                    f"  > {s['text'][:160].replace(chr(10), ' ')}..."
                                )

        # 질문 입력 폼
        with st.form("chat_input_form", clear_on_submit=True):
            c_in, c_btn = st.columns([4, 1])
            with c_in:
                user_text = st.text_input(
                    "질문 입력",
                    placeholder="궁금한 성과품 사례나 분야별 검토사항을 입력하세요...",
                    label_visibility="collapsed",
                )
            with c_btn:
                submitted = st.form_submit_button("전송", type="primary", use_container_width=True)

        if st.button("🗑️ 대화 내용 초기화", use_container_width=True):
            st.session_state.messages = [st.session_state.messages[0]]
            st.rerun()

        # 질문 처리 (직접 입력 또는 추천 버튼 클릭)
        active_query = user_text.strip() if (submitted and user_text.strip()) else st.session_state.pending_question
        if active_query:
            st.session_state.pending_question = None
            st.session_state.messages.append({"role": "user", "content": active_query, "sources": []})

            if not st.session_state.db_data or not st.session_state.db_data.get("chunks"):
                reply = "⚠️ 아직 학습된 폴더가 없습니다. 왼쪽 사이드바에서 먼저 **[폴더 스캔 및 AI 학습 시작]**을 진행해 주세요."
                sources = []
            else:
                with st.spinner("학습된 준공성과품을 검색하고 다분야 전문가 관점으로 분석 중입니다..."):
                    proj_f = st.session_state.get("filter_proj", "전체")
                    stage_f = st.session_state.get("filter_stage", "전체")
                    sources = retrieve_relevant_chunks(
                        st.session_state.db_data, active_query, api_key, proj_f, stage_f, top_k=6
                    )
                    reply = ask_urban_planning_ai(active_query, sources, api_key, model_name)

            st.session_state.messages.append({"role": "assistant", "content": reply, "sources": sources})
            st.rerun()


# ---------------------------------------------------------
# 7. 우측 하단 고정 플로팅 챗봇 버튼
# ---------------------------------------------------------
btn_label = "✖️ AI 챗봇 닫기" if st.session_state.chat_open else "💬 도시계획 AI 전문가"
if st.button(btn_label, key="floating_chat_btn"):
    st.session_state.chat_open = not st.session_state.chat_open
    st.rerun()