import streamlit as st
from dotenv import load_dotenv

# Load core modules
from extractor import extract_source_material, get_pdf_page_count
from generator import generate_questions
from pdf_builder import build_pdf

# Load local environment variables
load_dotenv()

# Set up page configurations with a wide layout
st.set_page_config(
    page_title="AI Test Generator Studio",
    page_icon="📝",
    layout="wide"
)

# Initialize Session State variables
if "generated_data" not in st.session_state:
    st.session_state.generated_data = None
if "uploaded_file_name" not in st.session_state:
    st.session_state.uploaded_file_name = None

# --- Sidebar Summary Panel ---
with st.sidebar:
    st.markdown("### 📊 Workspace Summary")
    if st.session_state.uploaded_file_name:
        st.info(f"**Active Document:**\n{st.session_state.uploaded_file_name}")
    else:
        st.warning("No document uploaded yet.")
        
    if st.session_state.generated_data:
        questions_list = st.session_state.generated_data.get("questions", [])
        total_questions = len(questions_list)
        st.metric(label="Total Questions in Pool", value=total_questions)
        
        # Show breakdown of current pool
        types_count = {}
        for q in questions_list:
            types_count[q["type"]] = types_count.get(q["type"], 0) + 1
            
        st.markdown("**Breakdown:**")
        for q_type, count in types_count.items():
            st.markdown(f"- {q_type}: `{count}`")
            
        # Button to clear session and start over
        if st.button("🔄 Clear & Start Over", use_container_width=True, type="secondary"):
            st.session_state.generated_data = None
            st.session_state.uploaded_file_name = None
            st.rerun()
    else:
        st.info("Upload a document and click 'Generate' to see the metrics summary.")

# --- Header Section ---
st.title("📝 AI Test Generator Studio")
st.write("An interactive space to upload material, refine AI-generated questions, and customize your final assessments.")

# Create horizontal tabs for the main workflow
tab_configure, tab_edit, tab_export = st.tabs([
    "📂 1. Configure & Generate", 
    "✍️ 2. Review & Edit Questions", 
    "💾 3. Export Assessments"
])

# ==========================================
# TAB 1: CONFIGURE & GENERATE
# ==========================================
with tab_configure:
    st.markdown("### Source Material & Settings")
    
    col_upload, col_settings = st.columns([0.45, 0.55])
    
    with col_upload:
        with st.container(border=True):
            st.markdown("#### Upload Document")
            uploaded_file = st.file_uploader(
                "Drag and drop or browse files", 
                type=["pdf", "docx", "txt"], 
                help="Support files up to 10MB in size"
            )
            
            # Interactive page range selector (only active for PDF uploads)
            force_ocr = False
            start_page = 1
            end_page = 1
            
            if uploaded_file:
                st.session_state.uploaded_file_name = uploaded_file.name
                
                if uploaded_file.name.lower().endswith(".pdf"):
                    st.markdown("---")
                    st.markdown("**PDF Range & Settings:**")
                    
                    # 1. Fetch page count
                    page_count = get_pdf_page_count(uploaded_file)
                    st.write(f"📄 Total Pages in File: `{page_count}`")
                    
                    # 2. Page Range Inputs
                    col_p1, col_p2 = st.columns(2)
                    with col_p1:
                        start_page = st.number_input("Start Page", min_value=1, max_value=page_count, value=1, step=1)
                    with col_p2:
                        # Default to processing the first 5 pages to keep generation times short (under 1 minute)
                        end_page = st.number_input("End Page", min_value=1, max_value=page_count, value=min(5, page_count), step=1)
                    
                    if end_page < start_page:
                        st.warning("⚠️ 'End Page' must be equal to or greater than 'Start Page'.")
                    
                    # 3. OCR checkbox
                    force_ocr = st.checkbox(
                        "📷 Treat as Scanned / Handwritten (OCR Mode)",
                        value=False,
                        help="Enable this if the PDF is made of photos, physical scans, or handwritten notes that cannot be highlighted."
                    )
                    
                    # Show warnings to guide user on large ranges
                    selected_pages = end_page - start_page + 1
                    if force_ocr and selected_pages > 8:
                        st.warning(f"⚠️ You selected {selected_pages} scanned pages. Processing more than 8 scanned pages in OCR mode can exceed 3 minutes. Consider limiting your range to 5 pages at a time.")
                    elif selected_pages > 25:
                        st.info(f"💡 You selected {selected_pages} pages. For optimal processing speed, we recommend chunking text inputs to 10-15 pages at a time.")

    with col_settings:
        with st.container(border=True):
            st.markdown("#### Select Question Types & Quantities")
            
            c1, c2 = st.columns(2)
            with c1:
                num_mcqs = st.number_input("Multiple Choice (MCQ)", min_value=0, max_value=50, value=3, step=1)
                num_fill = st.number_input("Fill-in-the-Blanks", min_value=0, max_value=50, value=2, step=1)
                num_numerical = st.number_input("Numerical", min_value=0, max_value=50, value=0, step=1)
            with c2:
                num_short = st.number_input("Short Answer", min_value=0, max_value=50, value=2, step=1)
                num_long = st.number_input("Long Answer", min_value=0, max_value=50, value=0, step=1)

            question_counts = {
                "MCQ": num_mcqs,
                "Short Answer": num_short,
                "Fill-in-the-Blanks": num_fill,
                "Long Answer": num_long,
                "Numerical": num_numerical
            }
            total_requested = sum(question_counts.values())

    # Generate button
    if st.button("⚡ Generate Assessment", type="primary", use_container_width=True):
        if not uploaded_file:
            st.error("Please upload a file in the column above.")
        elif total_requested == 0:
            st.error("Please configure at least 1 question to generate.")
        elif end_page < start_page and uploaded_file.name.lower().endswith(".pdf"):
            st.error("Your page range configuration is invalid (End Page is less than Start Page).")
        else:
            with st.status("Analyzing document...", expanded=True) as status:
                try:
                    # 1. Extract plain text or scanned images within our specified bounds
                    status.write("🔍 Step 1: Sub-selecting page range and reading contents...")
                    source_data = extract_source_material(
                        uploaded_file, 
                        uploaded_file.name, 
                        force_ocr=force_ocr,
                        start_page=int(start_page),
                        end_page=int(end_page)
                    )
                    
                    # 2. Validate extracted contents
                    if source_data["type"] == "text":
                        if not source_data["content"].strip():
                            st.error("The uploaded document appears to be empty or unscannable in this page range.")
                            status.update(label="Extraction failed", state="error")
                            st.stop()
                        status.write("📄 Step 2: Digital text segment extracted successfully.")
                    else:
                        num_pages = len(source_data["images"])
                        status.write(f"📷 Step 2: Converted {num_pages} selected scanned pages into optimized images.")
                    
                    # 3. Get questions from the LLM
                    status.write("🧠 Step 3: Transmitting material and running AI analysis...")
                    questions_dict = generate_questions(source_data, question_counts)
                    
                    # 4. Store raw dictionary in session state for editing
                    status.write("⚡ Step 4: Structuring question pool...")
                    st.session_state.generated_data = questions_dict
                    
                    # Update status indicator to complete
                    status.update(label="Assessment generated successfully!", state="complete", expanded=False)
                    st.success("Test generated! Please move to 'Tab 2' to review and edit.")
                    st.rerun()
                except Exception as e:
                    status.update(label="An error occurred", state="error")
                    st.error(f"Error during generation: {e}")

# ==========================================
# TAB 2: REVIEW & EDIT QUESTIONS
# ==========================================
with tab_edit:
    if not st.session_state.generated_data:
        st.info("No test has been generated yet. Please upload a file and generate questions in Tab 1.")
    else:
        st.markdown("### Interactive Assessment Editor")
        st.write("You can directly modify the text, options, and answers below. Your changes are saved dynamically.")
        
        questions = st.session_state.generated_data.get("questions", [])
        
        if not questions:
            st.warning("All questions have been deleted. Go back to Tab 1 to generate more.")
        
        for idx, q in enumerate(questions):
            with st.container(border=True):
                # Header row with index and a Delete Button
                col_title, col_delete = st.columns([0.85, 0.15])
                with col_title:
                    st.markdown(f"#### Question {idx + 1} `[{q['type']}]` ")
                with col_delete:
                    if st.button("🗑️ Delete", key=f"del_{idx}", use_container_width=True):
                        questions.pop(idx)
                        st.session_state.generated_data["questions"] = questions
                        st.rerun()
                
                # Editable Question Text
                updated_question = st.text_area(
                    "Question text:", 
                    value=q["question"], 
                    key=f"q_text_{idx}", 
                    height=80
                )
                questions[idx]["question"] = updated_question
                
                # If Multiple Choice, show inputs for the 4 options
                if q["type"] == "MCQ" and "options" in q:
                    st.write("**Edit Options:**")
                    opt_cols = st.columns(2)
                    for opt_idx, opt in enumerate(q["options"]):
                        col_target = opt_cols[opt_idx % 2]
                        with col_target:
                            updated_opt = st.text_input(
                                f"Option {chr(65 + opt_idx)}", 
                                value=opt, 
                                key=f"opt_val_{idx}_{opt_idx}"
                            )
                            questions[idx]["options"][opt_idx] = updated_opt
                
                # Editable Answer Key
                updated_answer = st.text_input(
                    "Correct Answer:", 
                    value=q["answer"], 
                    key=f"ans_val_{idx}"
                )
                questions[idx]["answer"] = updated_answer

# ==========================================
# TAB 3: EXPORT & DOWNLOAD
# ==========================================
with tab_export:
    if not st.session_state.generated_data or not st.session_state.generated_data.get("questions"):
        st.info("Please generate and review your questions in the previous tabs before exporting.")
    else:
        st.markdown("### Ready to Export")
        st.write("Clicking the buttons below compiles your latest edits from the review tab directly into your downloadable PDFs.")
        
        with st.spinner("Compiling your customized test documents..."):
            try:
                student_pdf_bytes = build_pdf(st.session_state.generated_data, is_teacher_copy=False)
                teacher_pdf_bytes = build_pdf(st.session_state.generated_data, is_teacher_copy=True)
                
                col_pdf_stud, col_pdf_teach = st.columns(2)
                
                with col_pdf_stud:
                    with st.container(border=True):
                        st.markdown("#### Student Copy")
                        st.write("Contains only formatted headings, instructions, question prompts, and response line-spacing.")
                        st.download_button(
                            label="⬇️ Download Student PDF",
                            data=student_pdf_bytes,
                            file_name="Student_Assessment.pdf",
                            mime="application/pdf",
                            use_container_width=True,
                            type="primary"
                        )
                        
                with col_pdf_teach:
                    with st.container(border=True):
                        st.markdown("#### Teacher Answer Key")
                        st.write("Identical structure to the student version, but includes your designated correct answers highlighted in red.")
                        st.download_button(
                            label="🔑 Download Teacher Key PDF",
                            data=teacher_pdf_bytes,
                            file_name="Teacher_Answer_Key.pdf",
                            mime="application/pdf",
                            use_container_width=True,
                            type="secondary"
                        )
                        
            except Exception as e:
                st.error(f"Error compiling PDFs: {e}")