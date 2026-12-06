
import streamlit as st
import pandas as pd
import re
import json
import time
import random
from io import BytesIO
from google import genai
from google.genai import types

# ==========================================
# 1. PAGE CONFIGURATION
# ==========================================

st.set_page_config(
    page_title="Pattarawadee Wanthanang - Kanji Master AI ",
    page_icon="🌸",
    layout="wide",
    initial_sidebar_state="expanded"
)

# ==========================================
# 2. CUSTOM CSS - CUTE JAPANESE THEME
# ==========================================

st.markdown("""
<style>

/* Main background */
.stApp {
    background-color: #FFF7FA;
}

/* Main content */
.block-container {
    padding-top: 2rem;
    padding-bottom: 3rem;
    max-width: 1200px;
}

/* Headings */
h1, h2, h3 {
    color: #9B5C80 !important;
    font-family: sans-serif;
}

/* Paragraph */
p, label {
    color: #6F5265;
}

/* Sidebar */
[data-testid="stSidebar"] {
    background-color: #FCE8F1;
}

/* Buttons */
.stButton > button {
    background-color: #E99ABC;
    color: white;
    border: none;
    border-radius: 15px;
    padding: 0.6rem 1.5rem;
    font-weight: bold;
    transition: 0.2s;
}

.stButton > button:hover {
    background-color: #D879A4;
    color: white;
    border: none;
}

/* Text area */
.stTextArea textarea {
    background-color: #FFFFFF;
    border: 2px solid #F3C6D9;
    border-radius: 15px;
    color: #60485A;
}

/* Cards */
.kanji-card {
    background-color: white;
    border: 1px solid #F5D4E2;
    border-radius: 18px;
    padding: 20px;
    margin-bottom: 15px;
    box-shadow: 0 3px 12px rgba(190, 120, 155, 0.08);
}

/* Hero banner */
.hero {
    background: linear-gradient(120deg, #F9DCE9, #EADFFA);
    border-radius: 25px;
    padding: 30px;
    margin-bottom: 25px;
    text-align: center;
}

/* Small labels */
.pink-label {
    background-color: #FCE8F1;
    color: #A34E7A;
    border-radius: 20px;
    padding: 5px 12px;
    font-size: 13px;
    font-weight: bold;
}

/* Info box */
.info-box {
    background-color: #FFFFFF;
    border-left: 5px solid #E99ABC;
    border-radius: 12px;
    padding: 15px;
    margin: 10px 0;
}

/* Divider */
hr {
    border-color: #F4D4E2;
}

</style>
""", unsafe_allow_html=True)


# ==========================================
# 3. GEMINI CLIENT
# ==========================================

@st.cache_resource
def get_client():
    api_key = st.secrets["GEMINI_API_KEY"]
    return genai.Client(api_key=api_key)


# ==========================================
# 4. EXTRACT KANJI
# ==========================================

def extract_kanji(text):

    kanji_list = re.findall(
        r"[\u3400-\u4DBF\u4E00-\u9FFF]",
        text
    )

    # Remove duplicate Kanji
    return list(dict.fromkeys(kanji_list))


# ==========================================
# 5. ANALYZE KANJI WITH GEMINI
# ==========================================

def analyze_kanji(text, kanji_list):

    client = get_client()

    prompt = f"""
You are an expert Japanese language teacher.

Analyze the Japanese text and the Kanji characters below.

Japanese text:
{text}

Kanji to analyze:
{", ".join(kanji_list)}

Return ONLY valid JSON in this format:

{{
  "results": [
    {{
      "kanji": "日",
      "jlpt_level": "N5",
      "reading": "にち / ひ",
      "meaning_th": "วัน, พระอาทิตย์",
      "example_sentence_jp": "日本へ行きます。",
      "example_sentence_th": "ไปประเทศญี่ปุ่น"
    }}
  ]
}}

Instructions:
1. Analyze every Kanji provided.
2. JLPT level must be N1, N2, N3, N4, or N5.
3. JLPT levels are estimates, not official classifications.
4. Explain meanings in Thai.
5. Give a new Japanese example sentence.
6. Translate the example sentence into Thai.
7. Use readings appropriate to the context.
8. Do not include Markdown or text outside JSON.
"""

    response = client.models.generate_content(
        model="gemini-3.5-flash-lite",
        contents=prompt,
        config=types.GenerateContentConfig(
            response_mime_type="application/json",
            temperature=0.2
        )
    )

    if not response.text:
        raise ValueError("Gemini returned an empty response.")

    return json.loads(response.text)


# ==========================================
# 6. PROCESS RESULTS
# ==========================================

def create_dataframe(data, kanji_list):

    results = data.get("results", [])

    # Keep only requested Kanji
    result_map = {}

    for item in results:
        kanji = item.get("kanji")

        if kanji in kanji_list:
            result_map[kanji] = item

    # Fill missing Kanji
    final_results = []

    for kanji in kanji_list:

        item = result_map.get(kanji, {})

        final_results.append({
            "Kanji": kanji,
            "JLPT Level (Estimated)": item.get(
                "jlpt_level", "ไม่ทราบ"
            ),
            "คำอ่าน": item.get(
                "reading", "ไม่ทราบ"
            ),
            "ความหมายภาษาไทย": item.get(
                "meaning_th", "ไม่พบข้อมูล"
            ),
            "ตัวอย่างประโยคภาษาญี่ปุ่น": item.get(
                "example_sentence_jp", "-"
            ),
            "ความหมายประโยคภาษาไทย": item.get(
                "example_sentence_th", "-"
            )
        })

    return pd.DataFrame(final_results)
# ==========================================
# KANJI GAME FUNCTIONS
# ==========================================

def start_new_game():

    df = st.session_state.kanji_df

    if df is None or df.empty:
        return False

    pairs = {}

    for index, row in df.iterrows():

        kanji = str(row["Kanji"]).strip()
        meaning = str(row["ความหมายภาษาไทย"]).strip()

        if (
            kanji
            and meaning
            and meaning not in ["-", "ไม่พบข้อมูล", "nan"]
        ):
            pairs[index] = {
                "kanji": kanji,
                "meaning": meaning
            }

    if not pairs:
        return False

    kanji_order = list(pairs.keys())
    meaning_order = list(pairs.keys())

    random.shuffle(kanji_order)
    random.shuffle(meaning_order)

    st.session_state.game_pairs = pairs
    st.session_state.game_kanji_order = kanji_order
    st.session_state.game_meaning_order = meaning_order

    st.session_state.matched_pairs = set()
    st.session_state.selected_kanji = None
    st.session_state.selected_meaning = None
    st.session_state.game_attempts = 0
    st.session_state.game_feedback = ""

    return True


def handle_game_choice(side, pair_id):

    selected_kanji = st.session_state.selected_kanji
    selected_meaning = st.session_state.selected_meaning

    matched = st.session_state.matched_pairs

    if side == "kanji":

        if selected_meaning is not None:

            st.session_state.game_attempts += 1

            if selected_meaning == pair_id:

                matched.add(pair_id)
                st.session_state.game_feedback = "correct"

            else:

                st.session_state.game_feedback = "wrong"

            st.session_state.selected_kanji = None
            st.session_state.selected_meaning = None

        else:

            if selected_kanji == pair_id:
                st.session_state.selected_kanji = None
            else:
                st.session_state.selected_kanji = pair_id

    elif side == "meaning":

        if selected_kanji is not None:

            st.session_state.game_attempts += 1

            if selected_kanji == pair_id:

                matched.add(pair_id)
                st.session_state.game_feedback = "correct"

            else:

                st.session_state.game_feedback = "wrong"

            st.session_state.selected_kanji = None
            st.session_state.selected_meaning = None

        else:

            if selected_meaning == pair_id:
                st.session_state.selected_meaning = None
            else:
                st.session_state.selected_meaning = pair_id

# ==========================================
# 7. SIDEBAR
# ==========================================

with st.sidebar:

    st.markdown(
        "<h1 style='text-align:center;'>🌸</h1>",
        unsafe_allow_html=True
    )

    st.markdown(
        "<h3 style='text-align:center;'>KANJI MASTER AI</h3>",
        unsafe_allow_html=True
    )

    st.markdown("---")

    page = st.radio(
    "🌷 MENU",
    [
        "🏠 Home",
        "🔍 Kanji Analyzer",
        "📚 My Results",
        "🎮 Kanji Game",
        "💗 About"
    ]
)

    st.markdown("---")

    st.markdown(
        "<p style='text-align:center;'>"
        "日本語を楽しく学ぼう！<br>"
        "Let's learn Japanese together!"
        "</p>",
        unsafe_allow_html=True
    )

    st.markdown(
        "<p style='text-align:center;'>🌸 🐰 🌸</p>",
        unsafe_allow_html=True
    )


# ==========================================
# 8. SESSION STATE
# ==========================================
if "kanji_df" not in st.session_state:
    st.session_state.kanji_df = None

if "source_text" not in st.session_state:
    st.session_state.source_text = ""
# Game session state

if "game_pairs" not in st.session_state:
    st.session_state.game_pairs = {}

if "game_kanji_order" not in st.session_state:
    st.session_state.game_kanji_order = []

if "game_meaning_order" not in st.session_state:
    st.session_state.game_meaning_order = []

if "matched_pairs" not in st.session_state:
    st.session_state.matched_pairs = set()

if "selected_kanji" not in st.session_state:
    st.session_state.selected_kanji = None

if "selected_meaning" not in st.session_state:
    st.session_state.selected_meaning = None

if "game_attempts" not in st.session_state:
    st.session_state.game_attempts = 0

if "game_feedback" not in st.session_state:
    st.session_state.game_feedback = ""

# ==========================================
# 9. HOME PAGE
# ==========================================

if page == "🏠 Home":

    st.markdown("""
    <div class="hero">
        <h1 style="color:#A34E7A;">🌸 Kanji Master AI - Pattarawadee Wanthanang - Basic prog🌸</h1>
        <h3 style="color:#865D80;">
            Your Cute Japanese Learning Assistant
        </h3>
        <p>
            Learn Japanese Kanji easily with Artificial Intelligence.
        </p>
        <p>日本語を楽しく学ぼう！</p>
    </div>
    """, unsafe_allow_html=True)

    st.subheader("🎀 Welcome to Kanji Master AI!")

    st.write(
        "ผู้ช่วยเรียนภาษาญี่ปุ่นที่ใช้ AI วิเคราะห์คันจิ "
        "พร้อมคำอ่าน ความหมายภาษาไทย และตัวอย่างประโยค"
    )

    col1, col2, col3 = st.columns(3)

    with col1:
        st.markdown("""
        <div class="kanji-card">
            <h2>🔍</h2>
            <h3>Kanji Analysis</h3>
            <p>วิเคราะห์คันจิจากข้อความภาษาญี่ปุ่น</p>
        </div>
        """, unsafe_allow_html=True)

    with col2:
        st.markdown("""
        <div class="kanji-card">
            <h2>📖</h2>
            <h3>Thai Meaning</h3>
            <p>เรียนรู้คำอ่านและความหมายภาษาไทย</p>
        </div>
        """, unsafe_allow_html=True)

    with col3:
        st.markdown("""
        <div class="kanji-card">
            <h2>📊</h2>
            <h3>Export Results</h3>
            <p>ดาวน์โหลดผลลัพธ์เป็น Excel และ CSV</p>
        </div>
        """, unsafe_allow_html=True)

    st.markdown("---")

    st.subheader("🌷 How to use")

    st.markdown("""
    1. เลือกเมนู **Kanji Analyzer**
    2. ป้อนข้อความภาษาญี่ปุ่น
    3. กดปุ่ม **Analyze Kanji**
    4. ดูผลการวิเคราะห์คันจิ
    5. ดาวน์โหลดผลลัพธ์ได้ตามต้องการ
    """)

    st.info(
        "💡 Tip: ลองป้อนประโยคภาษาญี่ปุ่นสั้น ๆ "
        "เพื่อเริ่มต้นเรียนรู้คันจิ"
    )


# ==========================================
# 10. KANJI ANALYZER PAGE
# ==========================================

elif page == "🔍 Kanji Analyzer":

    st.markdown(
        "<h1>🔍 Kanji Analyzer</h1>",
        unsafe_allow_html=True
    )

    st.write(
        "ใส่ข้อความภาษาญี่ปุ่นที่ต้องการวิเคราะห์ได้เลยค่ะ 🌸"
    )

    japanese_text = st.text_area(
        "🌷 Japanese Text",
        height=180,
        placeholder=(
            "例：私は毎日日本語を勉強します。\n"
            "学校で友達と話します。"
        )
    )

    col1, col2 = st.columns([1, 1])

    with col1:
        analyze_button = st.button(
            "🌸 Analyze Kanji",
            type="primary",
            use_container_width=True
        )

    with col2:
        clear_button = st.button(
            "🧹 Clear Text",
            use_container_width=True
        )

    if clear_button:
        st.session_state.kanji_df = None
        st.session_state.source_text = ""
        st.rerun()

    if analyze_button:

        if not japanese_text.strip():

            st.warning(
                "🌸 กรุณาป้อนข้อความภาษาญี่ปุ่นก่อนค่ะ"
            )

        else:

            kanji_list = extract_kanji(japanese_text)

            if not kanji_list:

                st.warning(
                    "ไม่พบตัวอักษรคันจิในข้อความนี้ค่ะ"
                )

            else:

                st.info(
                    f"พบคันจิที่ไม่ซ้ำกันทั้งหมด "
                    f"{len(kanji_list)} ตัว"
                )

                st.write("**Kanji Found:**")

                st.markdown(
                    " ".join(
                        f"`{k}`" for k in kanji_list
                    )
                )

                try:

                    with st.spinner(
                        "🌸 Gemini AI กำลังวิเคราะห์คันจิ..."
                    ):

                        data = None

                        # Retry temporary errors up to 3 attempts
                        for attempt in range(3):

                            try:

                                data = analyze_kanji(
                                    japanese_text,
                                    kanji_list
                                )

                                break

                            except Exception:

                                if attempt == 2:
                                    raise

                                time.sleep(2 * (attempt + 1))

                        df = create_dataframe(
                            data,
                            kanji_list
                        )

                        st.session_state.kanji_df = df
                        st.session_state.source_text = japanese_text

                    st.success(
                        "🎉 วิเคราะห์คันจิสำเร็จแล้วค่ะ!"
                    )

                except Exception as e:

                    st.error(
                        "ไม่สามารถวิเคราะห์คันจิได้ "
                        "กรุณาตรวจสอบอินเทอร์เน็ต API Key "
                        "และชื่อโมเดล Gemini"
                    )

                    st.code(str(e))


# ==========================================
# 11. MY RESULTS PAGE
# ==========================================

elif page == "📚 My Results":

    st.markdown(
        "<h1>📚 My Kanji Results</h1>",
        unsafe_allow_html=True
    )

    df = st.session_state.kanji_df

    if df is None or df.empty:

        st.info(
            "🌸 ยังไม่มีผลการวิเคราะห์ "
            "กรุณาไปที่ Kanji Analyzer ก่อนค่ะ"
        )

    else:

        # Summary metrics
        col1, col2 = st.columns(2)

        with col1:
            st.metric(
                "Total Kanji",
                len(df)
            )

        with col2:
            st.metric(
                "Unique Kanji",
                df["Kanji"].nunique()
            )

        st.markdown("---")

        # Search
        search_text = st.text_input(
            "🔎 Search Kanji or meaning"
        )

        # JLPT Filter
        jlpt_options = [
            "All",
            "N5",
            "N4",
            "N3",
            "N2",
            "N1",
            "ไม่ทราบ"
        ]

        selected_level = st.selectbox(
            "🎀 Filter by JLPT Level",
            jlpt_options
        )

        filtered_df = df.copy()

        if selected_level != "All":

            filtered_df = filtered_df[
                filtered_df["JLPT Level (Estimated)"]
                == selected_level
            ]

        if search_text:

            mask = filtered_df.astype(str).apply(
                lambda col: col.str.contains(
                    search_text,
                    case=False,
                    na=False
                )
            ).any(axis=1)

            filtered_df = filtered_df[mask]

        st.subheader("🌸 Kanji Table")

        st.dataframe(
            filtered_df,
            use_container_width=True,
            hide_index=True
        )

        st.markdown("---")

        st.subheader("💗 Kanji Learning Cards")

        for _, row in filtered_df.iterrows():

            with st.container(border=True):

                col1, col2 = st.columns([1, 4])

                with col1:

                    st.markdown(
                        f"<h1 style='text-align:center;"
                        f"color:#D879A4;'>{row['Kanji']}</h1>",
                        unsafe_allow_html=True
                    )

                    st.caption(
                        row["JLPT Level (Estimated)"]
                    )

                with col2:

                    st.markdown(
                        f"**คำอ่าน:** {row['คำอ่าน']}"
                    )

                    st.markdown(
                        f"**ความหมาย:** "
                        f"{row['ความหมายภาษาไทย']}"
                    )

                    st.markdown(
                        f"**ตัวอย่าง:** "
                        f"{row['ตัวอย่างประโยคภาษาญี่ปุ่น']}"
                    )

                    st.markdown(
                        f"**แปลไทย:** "
                        f"{row['ความหมายประโยคภาษาไทย']}"
                    )

        # CSV Download
        st.markdown("---")

        st.subheader("📥 Download Your Results")

        csv_data = df.to_csv(
            index=False,
            encoding="utf-8-sig"
        )

        st.download_button(
            "📄 Download CSV",
            data=csv_data,
            file_name="kanji_results.csv",
            mime="text/csv",
            use_container_width=True
        )

        # Excel Download
        excel_buffer = BytesIO()

        with pd.ExcelWriter(
            excel_buffer,
            engine="openpyxl"
        ) as writer:

            df.to_excel(
                writer,
                index=False,
                sheet_name="Kanji Analysis"
            )

        st.download_button(
            "📊 Download Excel",
            data=excel_buffer.getvalue(),
            file_name="kanji_results.xlsx",
            mime=(
                "application/vnd.openxmlformats-officedocument."
                "spreadsheetml.sheet"
            ),
            use_container_width=True
        )


# ==========================================
# 12. ABOUT PAGE
# ==========================================

# ==========================================
# 12. KANJI GAME PAGE
# ==========================================

elif page == "🎮 Kanji Game":

    st.markdown(
        "<h1>🎮 Kanji Matching Game</h1>",
        unsafe_allow_html=True
    )

    st.write(
        "🌸 สนุกกับการเรียนรู้คันจิ "
        "ด้วยเกมจับคู่ความหมายภาษาไทย!"
    )

    st.markdown("""
    <div class="hero">
        <h2 style="color:#A34E7A;">
            💗 Match the Kanji 💗
        </h2>
        <p>
            Choose a Kanji and match it with
            the correct Thai meaning.
        </p>
        <p>頑張って！Good Luck!</p>
    </div>
    """, unsafe_allow_html=True)

    df = st.session_state.kanji_df

    if df is None or df.empty:

        st.warning(
            "🌸 ยังไม่มีข้อมูลคันจิสำหรับเล่นเกม "
            "กรุณาไปวิเคราะห์ข้อความใน Kanji Analyzer ก่อนค่ะ"
        )

    else:

        # Start or restart game
        if st.button(
            "🔄 Start / Shuffle New Game",
            use_container_width=True
        ):

            if start_new_game():
                st.rerun()
            else:
                st.warning("ไม่พบข้อมูลความหมายสำหรับสร้างเกม")

        pairs = st.session_state.game_pairs

        if not pairs:

            st.info(
                "🎀 กด Start New Game เพื่อเริ่มเล่น "
                "โดยใช้ข้อมูลจากการวิเคราะห์คันจิ"
            )

        else:

            total = len(pairs)
            matched_count = len(
                st.session_state.matched_pairs
            )

            # Score dashboard
            col1, col2, col3 = st.columns(3)

            with col1:
                st.metric(
                    "🌸 Total Pairs",
                    total
                )

            with col2:
                st.metric(
                    "💗 Matched",
                    matched_count
                )

            with col3:
                st.metric(
                    "⭐ Attempts",
                    st.session_state.game_attempts
                )

            progress = matched_count / total

            st.progress(
                progress,
                text=f"Progress: {matched_count}/{total}"
            )

            st.markdown("---")

            st.subheader("🎀 Choose the Matching Cards")

            st.write(
                "เลือกคันจิทางซ้าย 1 ใบ "
                "จากนั้นเลือกความหมายทางขวา 1 ใบ"
            )

            left_col, right_col = st.columns(2)

            # Kanji cards
            with left_col:

                st.markdown("### 🌸 Kanji")

                for pair_id in st.session_state.game_kanji_order:

                    item = pairs[pair_id]

                    is_matched = (
                        pair_id in st.session_state.matched_pairs
                    )

                    is_selected = (
                        pair_id == st.session_state.selected_kanji
                    )

                    label = item["kanji"]

                    if is_matched:
                        label = "✅ " + label

                    elif is_selected:
                        label = "💗 " + label

                    if st.button(
                        label,
                        key=f"kanji_card_{pair_id}",
                        disabled=is_matched,
                        type="primary" if is_selected else "secondary",
                        use_container_width=True
                    ):

                        handle_game_choice(
                            "kanji",
                            pair_id
                        )

                        st.rerun()

            # Meaning cards
            with right_col:

                st.markdown("### 🌷 Thai Meaning")

                for pair_id in st.session_state.game_meaning_order:

                    item = pairs[pair_id]

                    is_matched = (
                        pair_id in st.session_state.matched_pairs
                    )

                    is_selected = (
                        pair_id == st.session_state.selected_meaning
                    )

                    label = item["meaning"]

                    if is_matched:
                        label = "✅ " + label

                    elif is_selected:
                        label = "💗 " + label

                    if st.button(
                        label,
                        key=f"meaning_card_{pair_id}",
                        disabled=is_matched,
                        type="primary" if is_selected else "secondary",
                        use_container_width=True
                    ):

                        handle_game_choice(
                            "meaning",
                            pair_id
                        )

                        st.rerun()

            # Feedback
            feedback = st.session_state.game_feedback

            if feedback == "correct":

                st.success(
                    "🎉 Correct! จับคู่ถูกต้องแล้วค่ะ เก่งมาก!"
                )

            elif feedback == "wrong":

                st.error(
                    "💦 Not quite! ลองจับคู่ใหม่อีกครั้งนะคะ"
                )

            # Game completed
            if matched_count == total:

                st.balloons()

                st.markdown("---")

                st.success(
                    "🏆 Congratulations! "
                    "คุณจับคู่คันจิครบทุกตัวแล้ว!"
                )

                st.markdown(
                    f"### 💗 Your Score: {matched_count}/{total}"
                )

                if st.session_state.game_attempts > 0:

                    accuracy = (
                        matched_count /
                        st.session_state.game_attempts
                    ) * 100

                    st.write(
                        f"Accuracy: {accuracy:.1f}%"
                    )

                if st.button(
                    "🌸 Play Again",
                    use_container_width=True
                ):

                    start_new_game()
                    st.rerun()

elif page == "💗 About":

    st.markdown(
        "<h1>💗 About Kanji Master AI</h1>",
        unsafe_allow_html=True
    )

    st.markdown("""
    <div class="kanji-card">
        <h2>🌸 About This Project</h2>
        <p>
        Kanji Master AI is a Japanese language learning
        application designed to help users understand
        Japanese Kanji with the support of Artificial Intelligence.
        </p>
        <p>
        The application analyzes Japanese text and provides
        Kanji readings, Thai meanings, estimated JLPT levels,
        and example sentences.
        </p>
    </div>
    """, unsafe_allow_html=True)

    st.subheader("🛠️ Technologies Used")

    st.markdown("""
    - **Python:** Main programming language
    - **Streamlit:** Web application framework
    - **Google Gemini API:** AI-powered Kanji analysis
    - **Pandas:** Data processing and tables
    - **JSON:** Structured AI responses
    """)

    st.markdown("---")

    st.markdown(
        "<h3 style='text-align:center;'>"
        "🌸 Thank you for learning with us! 🌸"
        "</h3>",
        unsafe_allow_html=True
    )


# ==========================================
# 13. FOOTER
# ==========================================

st.markdown("---")

st.markdown(
    """
    <p style="text-align:center; color:#B889A5;">
        🌸 Kanji Master AI | Powered by Google Gemini 🌸
        <br>
        日本語を楽しく学ぼう！
    </p>
    """,
    unsafe_allow_html=True
)
