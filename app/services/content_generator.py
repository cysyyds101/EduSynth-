from app.services.llm_service import llm_service
from app.services.prompt_templates import (
    SYSTEM_PROMPT,
    DOCUMENT_ANALYSIS_PROMPT,
    PPT_GENERATION_PROMPT,
    VIDEO_SCRIPT_PROMPT,
    FULL_GENERATION_PROMPT
)
from app.core.document_parser import parse_document, clean_text

class ContentGenerator:
    def __init__(self):
        self.llm = llm_service

    def analyze_document(self, content):
        prompt = DOCUMENT_ANALYSIS_PROMPT.format(content=content)
        return self.llm.call_llm(prompt, SYSTEM_PROMPT)

    def generate_ppt(self, content, analysis_report):
        prompt = PPT_GENERATION_PROMPT.format(
            content=content,
            analysis_report=analysis_report
        )
        return self.llm.call_llm(prompt, SYSTEM_PROMPT)

    def generate_video_script(self, content, ppt_outline):
        prompt = VIDEO_SCRIPT_PROMPT.format(
            content=content,
            ppt_outline=ppt_outline
        )
        return self.llm.call_llm(prompt, SYSTEM_PROMPT)

    def generate_full_content(self, file_path):
        raw_text = parse_document(file_path)
        content = clean_text(raw_text)

        if len(content) < 100:
            raise Exception("文档内容过短，无法生成教学资源")

        max_content_length = 2000
        if len(content) > max_content_length:
            content = content[:max_content_length] + "\n\n[文档内容已截断]"

        result = self.llm.call_llm(
            FULL_GENERATION_PROMPT.format(content=content),
            SYSTEM_PROMPT,
            temperature=0.7,
            max_tokens=1500
        )

        return {
            "content": content,
            "result": result
        }

content_generator = ContentGenerator()
