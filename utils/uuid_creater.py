import uuid

def get_text_uuid(text: str) -> str:
    return str(uuid.uuid5(uuid.NAMESPACE_DNS, text.strip()))

def get_random_uuid() -> str:
    return str(uuid.uuid4())