"""Small administrator-maintained quotation library; never stores chat history."""

import json
import os
import secrets
import threading
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field, field_validator


class EntryArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")
    category: str = Field(min_length=1, max_length=40)
    text: str = Field(min_length=1, max_length=1000)
    attribution: str = Field(default="", max_length=100)

    @field_validator("category", "text", "attribution")
    @classmethod
    def clean(cls, value):
        value = value.strip()
        if "\x00" in value:
            raise ValueError("文本包含空字符")
        return value


class DeleteArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: str = Field(pattern=r"^[a-f0-9]{16}$")


class Empty(BaseModel):
    model_config = ConfigDict(extra="forbid")


class QuoteLibrary:
    def __init__(self, api):
        self.api = api
        self.lock = threading.Lock()

    def path(self):
        path = Path(self.api.data_directory) / "quotes.json"
        if path.is_symlink():
            raise ValueError("语录文件不能使用符号链接")
        return path

    def read(self):
        path = self.path()
        if not path.exists():
            return []
        if path.stat().st_size > 2_000_000:
            raise ValueError("语录库超过大小限制")
        rows = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(rows, list) or len(rows) > 500:
            raise ValueError("语录库格式无效")
        for row in rows:
            EntryArgs.model_validate({key: row[key] for key in ("category", "text", "attribution")})
            DeleteArgs(id=row["id"])
        return rows

    def write(self, rows):
        path = self.path()
        temporary = path.with_name("quotes-" + secrets.token_hex(8) + ".tmp")
        try:
            with temporary.open("x", encoding="utf-8") as stream:
                temporary.chmod(0o600)
                json.dump(rows, stream, ensure_ascii=False)
            os.replace(temporary, path)
        finally:
            temporary.unlink(missing_ok=True)

    def choose(self, category):
        with self.lock:
            rows = [row for row in self.read() if row["category"] == category]
            if not rows:
                raise ValueError("此分类还没有收录语录，请先由管理员添加")
            return dict(secrets.choice(rows))

    def register(self):
        async def list_quotes(args):
            with self.lock:
                rows = self.read()
            return {"message": f"已收录 {len(rows)} 条语录", "text": json.dumps(rows, ensure_ascii=False)[:14000]}

        async def add_quote(args):
            if not args.category or not args.text:
                raise ValueError("分类和正文不能为空")
            with self.lock:
                rows = self.read()
                if len(rows) >= 500:
                    raise ValueError("最多收录500条语录")
                row = {"id": secrets.token_hex(8), **args.model_dump()}
                rows.append(row)
                self.write(rows)
            return {"message": "语录已收录", "text": row["id"]}

        async def delete_quote(args):
            with self.lock:
                rows = self.read()
                remaining = [row for row in rows if row["id"] != args.id]
                if len(rows) == len(remaining):
                    raise ValueError("语录不存在")
                self.write(remaining)
            return {"message": "语录已删除"}

        for name, label, schema, handler, mutating in [
            ("list_quotes", "查看语录库", Empty, list_quotes, False),
            ("add_quote", "收录语录", EntryArgs, add_quote, True),
            ("delete_quote", "删除语录", DeleteArgs, delete_quote, True),
        ]:
            self.api.admin_action(name=name, label=label, description=label, schema=schema,
                                  handler=handler, mutating=mutating, timeout=5)
