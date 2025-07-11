import uuid

def get_question_uuid(question: str) -> str:
    return str(uuid.uuid5(uuid.NAMESPACE_DNS, question.strip()))

def get_random_uuid() -> str:
    return str(uuid.uuid4())