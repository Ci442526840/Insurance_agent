import re
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import NotFoundError
from app.modules.claim.repository import ClaimRepository
from app.modules.claim.schemas import ClaimDetailOut, ClaimGuideOut, ClaimPageOut, ClaimSummaryOut
from app.modules.policy.service import PolicyService

_STEP_KEYWORDS = ("报案", "申请", "提交", "审核", "给付", "赔付", "通知", "保险公司")
_URL_PATTERN = re.compile(r"https?://[^\s<>\[\]()（）]+")


class ClaimService:
    """理赔只读服务与条款指引组织。"""

    def __init__(self, session: AsyncSession):
        self.session = session
        self.repository = ClaimRepository(session)
        self.policy_service = PolicyService(session)

    @staticmethod
    def _summary(claim, policy_number: str | None, product_name: str | None) -> ClaimSummaryOut:
        return ClaimSummaryOut(
            id=claim.id,
            policy_id=claim.policy_id,
            product_id=claim.product_id,
            claim_number=claim.claim_number,
            claim_type=claim.claim_type,
            amount=claim.amount,
            status=claim.status,
            status_message=claim.status_message,
            submitted_at=claim.submitted_at,
            updated_at=claim.updated_at,
            policy_number=policy_number,
            product_name=product_name,
        )

    @staticmethod
    def _detail(claim, policy_number: str | None, product_name: str | None) -> ClaimDetailOut:
        return ClaimDetailOut(
            id=claim.id,
            policy_id=claim.policy_id,
            product_id=claim.product_id,
            claim_number=claim.claim_number,
            claim_type=claim.claim_type,
            amount=claim.amount,
            status=claim.status,
            status_message=claim.status_message,
            submitted_at=claim.submitted_at,
            updated_at=claim.updated_at,
            policy_number=policy_number,
            product_name=product_name,
            description=claim.description,
        )

    async def list_by_user(
        self,
        user_id: int,
        *,
        policy_id: UUID | None = None,
        claim_number: str | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> ClaimPageOut:
        offset = (page - 1) * page_size
        rows = await self.repository.list_with_relations(
            user_id,
            policy_id=policy_id,
            claim_number=claim_number,
            offset=offset,
            limit=page_size,
        )
        total = await self.repository.count_by_user(
            user_id, policy_id=policy_id, claim_number=claim_number
        )
        return ClaimPageOut(
            items=[self._summary(*row) for row in rows],
            total=total,
            page=page,
            page_size=page_size,
        )

    async def get_owned(self, claim_id: UUID, user_id: int) -> ClaimDetailOut:
        row = await self.repository.find_owned_with_relations(claim_id, user_id)
        if row is None:
            raise NotFoundError("理赔记录不存在")
        return self._detail(*row)

    async def get_owned_by_number(self, claim_number: str, user_id: int) -> ClaimDetailOut:
        row = await self.repository.find_owned_by_number_with_relations(
            claim_number, user_id
        )
        if row is None:
            raise NotFoundError("理赔记录不存在")
        return self._detail(*row)

    async def get_claim_guide(self, policy_id: UUID, user_id: int) -> ClaimGuideOut:
        # 先校验保单归属，再允许按该保单产品检索条款。
        policy = await self.policy_service.get_owned(policy_id, user_id)

        from app.rag import retriever

        scored_chunks = await retriever.retrieve_with_scores(
            "保险金的申请 理赔流程 报案 材料清单 申请表 保险金的给付",
            k=5,
            product_id=policy.product_id,
        )
        chunks = [chunk for chunk, _ in scored_chunks]

        def relevance(chunk) -> int:
            path = " ".join(chunk.section_path or [])
            content = chunk.content or ""
            score = 0
            for keyword, weight in (
                ("保险金的申请", 20), ("保险金的给付", 15),
                ("索赔", 10), ("保险人的义务", 5),
            ):
                if keyword in path:
                    score += weight
            for keyword, weight in (
                ("保险金的申请", 2), ("理赔", 2), ("材料", 2),
                ("申请表", 2), ("保险金的给付", 2), ("报案", 1),
            ):
                if keyword in content:
                    score += weight
            return score

        chunks = sorted(chunks, key=relevance, reverse=True)[:5]
        sources = [
            {
                "source_id": f"ref-{index:03d}",
                "clause_name": chunk.clause_name,
                "section_path": chunk.section_path,
                "content": chunk.content,
                "score": round(score, 4),
            }
            for index, (chunk, score) in enumerate(scored_chunks, start=1)
        ]

        steps: list[str] = []
        materials: list[str] = []
        application_form_url: str | None = None
        material_labels = {
            "身份证": "身份证明", "病历": "病历资料", "诊断": "诊断证明",
            "发票": "医疗费用发票", "银行卡": "收款银行卡", "出院": "出院记录",
            "手术": "手术记录", "病理": "病理报告", "检查": "检查检验报告",
            "申请表": "理赔申请书", "清单": "费用清单",
        }
        for chunk in chunks:
            content = chunk.content or ""
            url_match = _URL_PATTERN.search(content)
            if url_match and application_form_url is None:
                application_form_url = url_match.group(0).rstrip("。；，,;")
            for sentence in re.split(r"[。；\n]", content):
                line = sentence.strip(" \t-•*")
                if not line:
                    continue
                if any(keyword in line for keyword in _STEP_KEYWORDS):
                    concise = line if len(line) <= 180 else line[:177] + "…"
                    if concise not in steps:
                        steps.append(concise)
            for keyword, label in material_labels.items():
                if keyword in content and label not in materials:
                    materials.append(label)
            if "意外" in content and ("公安" in content or "证明" in content):
                if "意外事故证明" not in materials:
                    materials.append("意外事故证明")

        return ClaimGuideOut(
            policy_id=policy.id,
            product_id=policy.product_id,
            steps=steps[:8],
            materials=materials[:12],
            application_form_url=application_form_url,
            sources=sources,
        )
