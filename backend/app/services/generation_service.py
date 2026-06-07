import os
import json
import uuid
from typing import Dict, Any, Optional, List

from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN

from app.core.config import settings


class GenerationService:
    def __init__(self):
        self.resource_dir = os.path.join(
            os.path.dirname(os.path.dirname(os.path.dirname(__file__))),
            "data",
            "resources",
        )
        os.makedirs(self.resource_dir, exist_ok=True)

    def generate_pptx(
        self, topic: str, content: Dict[str, Any], profile: Optional[Dict[str, Any]] = None
    ) -> str:
        prs = Presentation()
        prs.slide_width = Inches(13.333)
        prs.slide_height = Inches(7.5)

        title_slide_layout = prs.slide_layouts[0]
        slide = prs.slides.add_slide(title_slide_layout)
        title = slide.shapes.title
        subtitle = slide.placeholders[1]
        title.text = topic
        subtitle.text = content.get("subtitle", "智学 - 个性化学习资源")

        sections = content.get("sections", [])
        for section_idx, section in enumerate(sections):
            slide_layout = prs.slide_layouts[1]
            slide = prs.slides.add_slide(slide_layout)

            section_title = section.get("title", f"第{section_idx + 1}部分")
            section_body = section.get("body", "")

            title_shape = slide.shapes.title
            title_shape.text = section_title

            left = Inches(1)
            top = Inches(2)
            width = Inches(11)
            height = Inches(5)

            txBox = slide.shapes.add_textbox(left, top, width, height)
            tf = txBox.text_frame
            tf.word_wrap = True

            for line in section_body.split("\n"):
                p = tf.add_paragraph()
                p.text = line
                p.font.size = Pt(18)
                p.font.color.rgb = RGBColor(0x33, 0x33, 0x33)

            bullet_points = section.get("bullet_points", [])
            for bp in bullet_points:
                p = tf.add_paragraph()
                p.text = f"• {bp}"
                p.font.size = Pt(16)
                p.font.color.rgb = RGBColor(0x55, 0x55, 0x55)
                p.level = 1

        summary = content.get("summary", "")
        questions = content.get("questions", [])
        if questions:
            slide_layout = prs.slide_layouts[1]
            slide = prs.slides.add_slide(slide_layout)
            title_shape = slide.shapes.title
            title_shape.text = "思考题"

            left = Inches(1)
            top = Inches(2)
            width = Inches(11)
            height = Inches(5)

            txBox = slide.shapes.add_textbox(left, top, width, height)
            tf = txBox.text_frame
            tf.word_wrap = True

            for q in questions:
                p = tf.add_paragraph()
                p.text = f"Q: {q}"
                p.font.size = Pt(20)
                p.font.color.rgb = RGBColor(0x22, 0x22, 0x22)
                p.space_after = Pt(12)

        if summary:
            slide_layout = prs.slide_layouts[1]
            slide = prs.slides.add_slide(slide_layout)
            title_shape = slide.shapes.title
            title_shape.text = "总结"

            left = Inches(1)
            top = Inches(2)
            width = Inches(11)
            height = Inches(5)

            txBox = slide.shapes.add_textbox(left, top, width, height)
            tf = txBox.text_frame
            tf.word_wrap = True
            p = tf.add_paragraph()
            p.text = summary
            p.font.size = Pt(20)

        resource_id = str(uuid.uuid4())[:8]
        filename = f"pptx_{resource_id}.pptx"
        filepath = os.path.join(self.resource_dir, filename)
        prs.save(filepath)

        return filepath

    def generate_mindmap_markdown(self, topic: str, content: Dict[str, Any]) -> str:
        lines = [f"# {topic}"]
        lines.append("")

        nodes = content.get("nodes", content.get("sections", []))
        for idx, node in enumerate(nodes):
            node_title = node.get("title", f"节点{idx + 1}")
            lines.append(f"## {idx + 1}. {node_title}")

            children = node.get("children", node.get("bullet_points", []))
            for child in children:
                lines.append(f"  - {child}")

            lines.append("")

        lines.append("---")
        lines.append(f"*生成时间: {content.get('generated_at', '')}*")
        lines.append(f"*主题: {topic}*")

        mindmap_md = "\n".join(lines)

        resource_id = str(uuid.uuid4())[:8]
        filename = f"mindmap_{resource_id}.md"
        filepath = os.path.join(self.resource_dir, filename)
        with open(filepath, "w", encoding="utf-8") as f:
            f.write(mindmap_md)

        return filepath

    def format_exercise(self, exercise_data: Dict[str, Any]) -> Dict[str, Any]:
        formatted = {
            "title": exercise_data.get("title", "练习"),
            "type": exercise_data.get("type", "practice"),
            "questions": [],
            "metadata": {
                "total_questions": 0,
                "difficulty": exercise_data.get("difficulty", 3),
                "estimated_time": 0,
            },
        }

        questions = exercise_data.get("questions", [])
        for q_idx, q in enumerate(questions):
            question = {
                "id": f"q_{q_idx + 1}",
                "number": q_idx + 1,
                "type": q.get("type", "single_choice"),
                "content": q.get("content", ""),
                "options": q.get("options", []),
                "answer": q.get("answer", ""),
                "explanation": q.get("explanation", ""),
                "difficulty": q.get("difficulty", 3),
                "estimated_time": q.get("estimated_time", 60),
                "knowledge_points": q.get("knowledge_points", []),
            }

            if question["type"] == "code":
                question["starter_code"] = q.get("starter_code", "")
                question["test_cases"] = q.get("test_cases", [])
                question["language"] = q.get("language", "python")

            formatted["questions"].append(question)
            formatted["metadata"]["total_questions"] += 1
            formatted["metadata"]["estimated_time"] += question["estimated_time"]

        return formatted

    def create_video_script(
        self,
        topic: str,
        content: Dict[str, Any],
        profile: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        cognition_style = "visual"
        if profile:
            cognition_style = profile.get("cognitive_style", "visual")

        script = {
            "title": topic,
            "duration": content.get("duration", 600),
            "scenes": [],
            "metadata": {
                "cognitive_style": cognition_style,
                "target_duration": content.get("duration", 600),
            },
        }

        sections = content.get("sections", [])
        scene_duration = max(30, 600 // max(len(sections), 1))

        script["scenes"].append(
            {
                "scene_number": 0,
                "type": "intro",
                "title": "开场介绍",
                "narration": f"欢迎来到智学课堂。今天我们来学习「{topic}」。",
                "visual_description": "课程标题动画，简洁背景",
                "duration": 15,
            }
        )

        for idx, section in enumerate(sections):
            scene = {
                "scene_number": idx + 1,
                "type": "content",
                "title": section.get("title", f"第{idx + 1}节"),
                "narration": section.get("narration", section.get("body", "")),
                "visual_description": section.get(
                    "visual_description", section.get("diagram", "相关知识点图解")
                ),
                "duration": section.get("duration", scene_duration),
            }

            if "key_points" in section:
                scene["key_points"] = section["key_points"]

            script["scenes"].append(scene)

        script["scenes"].append(
            {
                "scene_number": len(sections) + 1,
                "type": "summary",
                "title": "总结回顾",
                "narration": content.get("summary", f"以上就是「{topic}」的核心内容，让我们回顾一下要点。"),
                "visual_description": "知识要点总结",
                "duration": 30,
            }
        )

        resource_id = str(uuid.uuid4())[:8]
        filename = f"video_script_{resource_id}.json"
        filepath = os.path.join(self.resource_dir, filename)
        with open(filepath, "w", encoding="utf-8") as f:
            json.dump(script, f, ensure_ascii=False, indent=2)

        script["filepath"] = filepath
        return script

    def generate_code_exercise(
        self,
        topic: str,
        language: str = "python",
        difficulty: int = 3,
    ) -> Dict[str, Any]:
        template_exercises = {
            "python": {
                "title": f"Python编程练习 - {topic}",
                "content": f"请完成以下与「{topic}」相关的编程练习",
                "starter_code": self._get_python_starter_code(topic),
                "test_cases": self._get_default_test_cases(),
                "hints": [
                    f"先理解「{topic}」的基本概念",
                    "注意边界条件处理",
                    "考虑代码的时间复杂度和空间复杂度",
                ],
            },
            "javascript": {
                "title": f"JavaScript编程练习 - {topic}",
                "content": f"请完成以下与「{topic}」相关的编程练习",
                "starter_code": "function solution(input) {\n  // 在这里编写代码\n  return input;\n}\n",
                "test_cases": self._get_default_test_cases(),
                "hints": [
                    f"先理解「{topic}」的基本概念",
                    "注意边界条件处理",
                    "考虑代码的时间复杂度和空间复杂度",
                ],
            },
        }

        exercise = template_exercises.get(
            language, template_exercises["python"]
        )

        exercise["language"] = language
        exercise["difficulty"] = difficulty
        exercise["topic"] = topic

        resource_id = str(uuid.uuid4())[:8]
        filename = f"code_exercise_{resource_id}.json"
        filepath = os.path.join(self.resource_dir, filename)
        with open(filepath, "w", encoding="utf-8") as f:
            json.dump(exercise, f, ensure_ascii=False, indent=2)

        exercise["filepath"] = filepath
        return exercise

    def _get_python_starter_code(self, topic: str) -> str:
        return f"""from typing import List, Dict, Any

def solution(data: Any) -> Any:
    \"\"\"
    解决与「{topic}」相关的问题
    
    Args:
        data: 输入数据
    
    Returns:
        处理结果
    \"\"\"
    # 在这里编写你的代码
    pass

# 测试代码
if __name__ == "__main__":
    test_input = []
    result = solution(test_input)
    print(f"结果: {{result}}")
"""

    def _get_default_test_cases(self) -> List[Dict[str, Any]]:
        return [
            {"input": "[]", "expected": "[]", "description": "空输入"},
            {"input": "[1]", "expected": "[1]", "description": "单元素输入"},
        ]

    def save_resource_to_storage(
        self, resource_data: Dict[str, Any], resource_type: str
    ) -> str:
        if resource_type not in settings.ALLOWED_RESOURCE_TYPES:
            raise ValueError(
                f"不支持的资源类型: {resource_type}，支持的类型: {settings.ALLOWED_RESOURCE_TYPES}"
            )

        resource_id = resource_data.get("id", str(uuid.uuid4())[:8])
        filename = f"{resource_type}_{resource_id}.json"

        if resource_type == "ppt":
            filepath = self.generate_pptx(
                resource_data.get("topic", ""),
                resource_data.get("content", {}),
            )
            return filepath

        if resource_type == "mindmap":
            filepath = self.generate_mindmap_markdown(
                resource_data.get("topic", ""),
                resource_data.get("content", {}),
            )
            return filepath

        if resource_type == "code":
            code_data = self.generate_code_exercise(
                resource_data.get("topic", ""),
                resource_data.get("language", "python"),
                resource_data.get("difficulty", 3),
            )
            return code_data.get("filepath", "")

        if resource_type == "exercise":
            formatted = self.format_exercise(resource_data)
            filename = f"exercise_{resource_id}.json"
            filepath = os.path.join(self.resource_dir, filename)
            with open(filepath, "w", encoding="utf-8") as f:
                json.dump(formatted, f, ensure_ascii=False, indent=2)
            return filepath

        if resource_type == "video":
            script = self.create_video_script(
                resource_data.get("topic", ""),
                resource_data.get("content", {}),
            )
            return script.get("filepath", "")

        filepath = os.path.join(self.resource_dir, filename)
        with open(filepath, "w", encoding="utf-8") as f:
            json.dump(resource_data, f, ensure_ascii=False, indent=2)

        return filepath


generation_service = GenerationService()