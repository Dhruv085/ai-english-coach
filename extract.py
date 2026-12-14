import pdfplumber
import sys

def extract_pdf():
    try:
        with pdfplumber.open(r'C:\Users\dhruv\OneDrive\Documents\AntiGravity\AI Coach(English)\Inspiration\Traning Exercise\Impromptu Speaking.pdf') as pdf:
            text = ""
            for i, page in enumerate(pdf.pages):
                page_text = page.extract_text()
                if page_text:
                    text += f"\n--- PAGE {i+1} ---\n{page_text}"
            
            with open('pdf_output.txt', 'w', encoding='utf-8') as f:
                f.write(text)
            print("Extraction successful.")
    except Exception as e:
        print(f"Error: {e}")

if __name__ == '__main__':
    extract_pdf()
