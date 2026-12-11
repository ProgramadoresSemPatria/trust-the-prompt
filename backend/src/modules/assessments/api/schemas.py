from pydantic import BaseModel, Field


class QuizStart(BaseModel):
    area: str
    languages: list[str] = Field(min_length=1, max_length=5)


class QuizGrade(BaseModel):
    quizId: str
    token: str = ""
    answers: list[dict]
    languages: list[str] = []


class ExamRef(BaseModel):
    quizId: str
    token: str = ""


class DraftBody(ExamRef):
    kind: str = "quiz"
    phase: str = ""
    answers: list[dict] | None = None
    drafts: dict | None = None
    files: list[dict] | None = None
    step: int | None = None
    phaseNoticeDismissed: bool | None = None


class DebugRunBody(ExamRef):
    taskId: str
    language: str = ""
    code: str = ""


class FixesBody(ExamRef):
    fixes: list[dict]


class ChatBody(ExamRef):
    message: str
    files: list[dict] = []


class SaveBody(ExamRef):
    files: list[dict] = []
    code: str = ""
    final: bool = False


class TerminalBody(ExamRef):
    files: list[dict] = []
    command: str = ""


class DefenseBody(ExamRef):
    picks: list[dict]
    stage: str = "complete"
    log: list[str] = []


class ScoreBody(ExamRef):
    generate: bool = False


class NotificationDispatchResponse(BaseModel):
    emails_sent: int = 0
