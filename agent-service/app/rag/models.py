from sqlalchemy import BigInteger, String, Text
from sqlalchemy.orm import mapped_column, Mapped
from uuid import UUID
from app.common.models import Base, CreateAtMixin, UpdateAtMixin
from sqlalchemy.dialects.postgresql import UUID as PG_UUID, ARRAY



class ParentChunk(Base, CreateAtMixin):
    """父知识块"""

    __tablename__ = "parent_chunks"

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True)
    product_id: Mapped[int] = mapped_column(BigInteger)
    clause_name: Mapped[str] = mapped_column(String(300))
    section_path: Mapped[list[str]] = mapped_column(
        ARRAY(Text),
        default=list,
    )
    content: Mapped[str] = mapped_column(Text)
