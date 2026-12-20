"""题面与答案的存储格式。

这些字段以文本保存，内容是 JSON：

    编程题提交      {"language": "cpp", "files": [{"name": "main.cpp", "content": "..."}]}
    选择/简答的答案  {"answers": ["选项文本", null, ...]}，null 表示未选中
    题面            {"stem": "题干", "items": ["选项或小题", ...]}

旧数据使用 <-&...&-> 分隔符拼接，内容中一旦出现分隔符就会解析错，因此只保留读取支持，
不再写入。前端的对应实现在 frontend/src/utils/answer.ts。
"""
import json
import re
from dataclasses import dataclass

LEGACY_BLOCK = re.compile(r'<-&(.*?)&->', re.DOTALL)
LEGACY_STEM = re.compile(r'\^stem(.*)stem\$', re.DOTALL)
LEGACY_NOT_SELECTED = 'incorrect'

MAX_FILES = 10
MAX_TOTAL_BYTES = 256 * 1024

SOURCE_SUFFIXES = {
    'cpp': ('.cpp', '.cc', '.cxx', '.h', '.hpp'),
    'java': ('.java',),
}
# 首字符不能是 . 或 -，且不允许任何路径分隔符
FILE_NAME = re.compile(r'\w[\w.\-]{0,63}')


class InvalidAnswer(ValueError):
    """提交内容不合法，消息可以直接展示给用户。"""


@dataclass(frozen=True)
class CodeAnswerContent:
    language: str
    files: dict[str, str]


def _load_json(raw, key):
    if not raw or not raw.lstrip().startswith('{'):
        return None
    try:
        data = json.loads(raw)
    except ValueError:
        return None
    return data if isinstance(data, dict) and key in data else None


def parse_code(raw):
    """解析并校验编程题提交。文件名在这里校验后，后续流程可以放心使用。"""
    if not isinstance(raw, str):
        raise InvalidAnswer('提交内容格式不正确')
    data = _load_json(raw, 'files')
    if data is not None:
        language = data.get('language')
        try:
            pairs = [(item['name'], item['content']) for item in data['files']]
        except (TypeError, KeyError):
            raise InvalidAnswer('提交内容格式不正确') from None
    else:
        blocks = LEGACY_BLOCK.findall(raw)
        if len(blocks) < 3 or len(blocks) % 2 == 0:
            raise InvalidAnswer('提交内容格式不正确')
        language = blocks[0]
        pairs = list(zip(blocks[1::2], blocks[2::2]))

    if not isinstance(language, str) or language not in SOURCE_SUFFIXES:
        raise InvalidAnswer('不支持的编程语言')
    if not pairs:
        raise InvalidAnswer('没有提交任何代码文件')
    if len(pairs) > MAX_FILES:
        raise InvalidAnswer(f'最多提交 {MAX_FILES} 个文件')

    files = {}
    total = 0
    for name, content in pairs:
        if not isinstance(name, str) or not isinstance(content, str):
            raise InvalidAnswer('提交内容格式不正确')
        if not FILE_NAME.fullmatch(name):
            raise InvalidAnswer(f'文件名不合法：{name[:80]}')
        if not name.endswith(SOURCE_SUFFIXES[language]):
            allowed = ' '.join(SOURCE_SUFFIXES[language])
            raise InvalidAnswer(f'文件 {name} 的扩展名不合法，{language} 只支持 {allowed}')
        if name in files:
            raise InvalidAnswer(f'文件名重复：{name}')
        total += len(content.encode('utf-8', 'surrogatepass'))
        files[name] = content
    if total > MAX_TOTAL_BYTES:
        raise InvalidAnswer(f'代码总大小不能超过 {MAX_TOTAL_BYTES // 1024} KB')
    return CodeAnswerContent(language, files)


def parse_selected(raw):
    """返回选择题中被选中的选项，统一为小写。"""
    data = _load_json(raw, 'answers')
    if data is not None:
        answers = data['answers'] if isinstance(data['answers'], list) else []
        return [item.lower() for item in answers if isinstance(item, str)]
    return [item.lower() for item in LEGACY_BLOCK.findall(raw or '') if item != LEGACY_NOT_SELECTED]


def parse_stem(content_problem):
    data = _load_json(content_problem, 'stem')
    if data is not None:
        return str(data['stem'])
    match = LEGACY_STEM.search(content_problem)
    return match.group(1).strip() if match else content_problem
