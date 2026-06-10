from fpdf import FPDF

def sanitize_text(text: str) -> str:
    """
    Translates common Unicode symbols that are unsupported by 
    standard PDF fonts (like Helvetica) into safe ASCII approximations.
    """
    if not isinstance(text, str):
        return ""
        
    replacements = {
        "\u2018": "'",   # Left smart single quote ‘
        "\u2019": "'",   # Right smart single quote ’
        "\u201c": '"',   # Left smart double quote “
        "\u201d": '"',   # Right smart double quote ”
        "\u2013": "-",   # En dash –
        "\u2014": "-",   # Em dash —
        "\u2022": "*",   # Bullet point •
        "\u2026": "...", # Ellipsis …
        "\u00a0": " ",   # Non-breaking space
        "\u00b4": "'",   # Acute accent ´
        "\u0060": "'",   # Grave accent `
    }
    
    # 1. Swap out known smart characters
    for original, replacement in replacements.items():
        text = text.replace(original, replacement)
        
    # 2. Strict safety fallback: convert any remaining un-encodable characters
    # to a safe representation (replacing unknown characters with '?')
    encoded = text.encode("latin-1", errors="replace")
    return encoded.decode("latin-1")


class TestPDF(FPDF):
    """
    Custom FPDF class that automatically renders a consistent 
    header and footer on every page.
    """
    def __init__(self, title_text, subtitle_text=""):
        super().__init__()
        # Ensure header/subtitle text is sanitized when class is initialized
        self.title_text = sanitize_text(title_text)
        self.subtitle_text = sanitize_text(subtitle_text)
        self.set_auto_page_break(auto=True, margin=15)
        
    def header(self):
        # Header title
        self.set_font("Helvetica", "B", 16)
        self.cell(w=self.epw, h=10, text=self.title_text, align="C", new_x="LMARGIN", new_y="NEXT")
        
        # Subtitle
        if self.subtitle_text:
            self.set_font("Helvetica", "I", 10)
            self.cell(w=self.epw, h=6, text=self.subtitle_text, align="C", new_x="LMARGIN", new_y="NEXT")
        
        self.ln(3)
        # Horizontal rule
        self.line(10, self.get_y(), 200, self.get_y())
        self.ln(5)

    def footer(self):
        self.set_y(-15)
        self.set_font("Helvetica", "I", 8)
        self.cell(w=self.epw, h=10, text=f"Page {self.page_no()}/{{nb}}", align="C", new_x="LMARGIN", new_y="NEXT")


def build_pdf(test_data: dict, is_teacher_copy: bool = False) -> bytes:
    """
    Builds the PDF document using the parsed quiz dictionary.
    Returns the final PDF as a bytes object.
    """
    title = "Generated Class Assessment"
    subtitle = "Teacher Answer Key" if is_teacher_copy else "Student Copy"
    
    pdf = TestPDF(title, subtitle)
    pdf.alias_nb_pages()
    pdf.add_page()
    
    questions = test_data.get("questions", [])
    
    for i, q in enumerate(questions, 1):
        q_type = q.get("type", "Question")
        # Sanitize the raw question text from the LLM
        q_text = sanitize_text(q.get("question", ""))
        options = q.get("options", [])
        answer = sanitize_text(q.get("answer", ""))
        
        if pdf.get_y() > 240:
            pdf.add_page()
            
        # 1. Question Number and Type
        pdf.set_font("Helvetica", "B", 11)
        pdf.multi_cell(w=pdf.epw, h=6, text=f"Q{i}. [{q_type}]", new_x="LMARGIN", new_y="NEXT")
        
        # 2. Question Text
        pdf.set_font("Helvetica", "", 11)
        pdf.multi_cell(w=pdf.epw, h=6, text=q_text, new_x="LMARGIN", new_y="NEXT")
        pdf.ln(2)
        
        # 3. Multiple Choice Options
        if q_type == "MCQ" and options:
            letters = ["A", "B", "C", "D"]
            for opt_idx, option in enumerate(options):
                prefix = letters[opt_idx] if opt_idx < len(letters) else "-"
                sanitized_option = sanitize_text(option)
                pdf.multi_cell(w=pdf.epw, h=6, text=f"    {prefix}. {sanitized_option}", new_x="LMARGIN", new_y="NEXT")
            pdf.ln(2)
            
        # 4. Answers (Teacher Copy) vs Writing Spaces (Student Copy)
        if is_teacher_copy:
            if answer:
                pdf.set_font("Helvetica", "B", 10)
                pdf.set_text_color(220, 50, 50)  # Red color
                pdf.multi_cell(w=pdf.epw, h=6, text=f"Correct Answer: {answer}", new_x="LMARGIN", new_y="NEXT")
                pdf.set_text_color(0, 0, 0)      # Reset to black
                pdf.ln(4)
        else:
            if q_type in ["Short Answer", "Numerical"]:
                pdf.ln(12)
            elif q_type == "Long Answer":
                pdf.ln(24)
            else:
                pdf.ln(4)
                
    return bytes(pdf.output())