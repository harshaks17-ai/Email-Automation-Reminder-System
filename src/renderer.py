# src/renderer.py
import jinja2
import markdown

# Set up the isolated Jinja2 template environment
jinja_env = jinja2.Environment(loader=jinja2.BaseLoader(), autoescape=True)

def render_email(subject_tmpl: str, body_md_tmpl: str, context: dict) -> tuple[str, str]:
    """Merges variables and seamlessly converts Markdown text into a clean HTML layout."""
    # 1. Dynamically render Jinja tags (like {{name}} and {{title}}) safely
    subj = jinja_env.from_string(subject_tmpl).render(**context)
    body_md = jinja_env.from_string(body_md_tmpl).render(**context)
    
    # 2. Use the official markdown library to convert the whole text file cleanly
    # We use 'nl2br' to handle regular line breaks elegantly
    html_content = markdown.markdown(body_md, extensions=["extra", "nl2br"])
        
    return subj, html_content