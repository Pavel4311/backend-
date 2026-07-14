from datetime import datetime
from typing import Literal, Optional
from pydantic import BaseModel, Field, field_validator


SourceTypeLiteral = Literal["publication", "scenario", "edit", "external"]
StatusLiteral = Literal["pending", "approved", "rejected", "cancelled"]


class CreateApprovalRequest(BaseModel):
    sourceType: SourceTypeLiteral = Field(..., description="Type of source content")
    sourceId: str = Field(..., min_length=1, max_length=128)
    title: str = Field(..., min_length=1, max_length=512)
    description: Optional[str] = Field(None, max_length=4000)
    reviewerUserIds: list[str] = Field(..., min_length=1)

    @field_validator("reviewerUserIds")
    @classmethod
    def dedupe_reviewers(cls, v: list[str]) -> list[str]:
        seen = []
        seen_set = set()
        for x in v:
            if x not in seen_set:
                seen.append(x)
                seen_set.add(x)
        return seen


class ApprovePayload(BaseModel):
    comment: str = Field(..., min_length=1, max_length=4000)


class RejectPayload(BaseModel):
    reason: str = Field(..., min_length=1, max_length=4000)


class CancelPayload(BaseModel):
    reason: str = Field(..., min_length=1, max_length=4000)


class ReviewerOut(BaseModel):
    userId: str

    class Config:
        from_attributes = True


class ApprovalRequestOut(BaseModel):
    id: str
    workspaceId: str
    sourceType: SourceTypeLiteral
    sourceId: str
    title: str
    description: Optional[str]
    createdByUserId: str
    status: StatusLiteral
    decidedByUserId: Optional[str]
    decisionComment: Optional[str]
    rejectReason: Optional[str]
    cancelReason: Optional[str]
    version: int
    createdAt: datetime
    updatedAt: datetime
    reviewers: list[ReviewerOut]


class ApprovalRequestListOut(BaseModel):
    items: list[ApprovalRequestOut]
    page: int
    limit: int
    total: int


class ErrorOut(BaseModel):
    error: str
    message: str
    details: Optional[dict] = None
