"""Test suite for universal resume parser."""

import os
from utils.resume_parser import extract_text_from_file, heuristic_parse_text, parse_and_save_resume


SAMPLE_LATEX_RESUME = r"""
\documentclass{article}
\begin{document}
\textbf{Alex Johnson} \\
Email: alex.johnson@example.com \\
Phone: +1 415 555 2671 \\
LinkedIn: linkedin.com/in/alexj \\
GitHub: github.com/alexj

\section*{Skills}
Python, Playwright, React, Docker, Git, REST APIs
\end{document}
"""


def test_resume_parser_latex_and_text():
    sample_tex_path = "test_sample_resume.tex"
    sample_out_json = "test_output_resume.json"

    with open(sample_tex_path, "w", encoding="utf-8") as f:
        f.write(SAMPLE_LATEX_RESUME)

    try:
        raw_text = extract_text_from_file(sample_tex_path)
        assert "alex.johnson@example.com" in raw_text

        profile = parse_and_save_resume(sample_tex_path, sample_out_json)
        assert profile.personal.email == "alex.johnson@example.com"
        assert "Python" in profile.skills
        assert "Playwright" in profile.skills
        assert os.path.exists(sample_out_json)
        print("[test] Universal resume parser successfully parsed LaTeX resume.")
    finally:
        if os.path.exists(sample_tex_path):
            os.remove(sample_tex_path)
        if os.path.exists(sample_out_json):
            os.remove(sample_out_json)


if __name__ == "__main__":
    test_resume_parser_latex_and_text()

