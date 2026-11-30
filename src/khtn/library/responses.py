"""Native Responses wire adapter. No tools, stored conversations or model-authored usage."""

import json
from khtn.domain.errors import DomainError, require


def obj(properties):
    return {
        "type": "object",
        "properties": properties,
        "required": list(properties),
        "additionalProperties": False,
    }


def array(items):
    return {"type": "array", "items": items}


def output_schema(operation):
    string = {"type": "string"}
    if operation == "VERIFY":
        return obj(
            {
                "verdicts": array(
                    obj(
                        {
                            "candidate_index": {"type": "integer"},
                            **{
                                k: {"type": "boolean"}
                                for k in (
                                    "question_supported",
                                    "answer_supported",
                                    "explanation_supported",
                                    "settings_match",
                                )
                            },
                            "rationale": string,
                            "evidence": array(obj({"passage_id": string, "excerpt": string})),
                        }
                    )
                )
            }
        )
    return obj(
        {
            "candidates": array(
                obj(
                    {
                        "content": obj(
                            {
                                **{k: string for k in ("question", "answer", "explanation", "additions")},
                                "choices": array(string),
                            }
                        ),
                        "citations": array(
                            obj({k: string for k in ("document_id", "version_id", "passage_id", "excerpt")})
                        ),
                    }
                )
            ),
            "gap": {"type": ["string", "null"]},
        }
    )


def request_payload(payload):
    # Only the fixed system prompt is privileged. Source/settings/candidate text
    # goes into a user data message and cannot add tool or system messages.
    data = {k: v for k, v in payload.items()
            if k not in {"system", "model", "max_output_tokens", "temperature"}}
    return {
        "model": payload["model"],
        "instructions": payload["system"],
        "input": [
            {
                "role": "user",
                "content": [{"type": "input_text", "text": json.dumps(data, ensure_ascii=False)}],
            }
        ],
        "max_output_tokens": payload["max_output_tokens"],
        "temperature": payload.get("temperature", 0.0),
        "store": False,
        "stream": False,
        "tools": [],
        "text": {
            "format": {
                "type": "json_schema",
                "name": "library_" + payload["operation"].lower(),
                "strict": True,
                "schema": output_schema(payload["operation"]),
            }
        },
    }


def normalize(response, operation):
    require(isinstance(response, dict), "PROVIDER_INVALID_OUTPUT", "Phản hồi AI không hợp lệ.", 422)
    require(
        response.get("status") == "completed",
        "PROVIDER_INCOMPLETE",
        "AI chưa hoàn tất câu trả lời. Chọn ít câu hơn và thử lại.",
        422,
    )
    output = response.get("output")
    require(isinstance(output, list), "PROVIDER_INVALID_OUTPUT", "Thiếu nội dung phản hồi AI.", 422)
    texts = []
    for item in output:
        require(isinstance(item, dict), "PROVIDER_INVALID_OUTPUT", "Nội dung AI không hợp lệ.", 422)
        if item.get("type") == "reasoning":
            continue
        require(
            item.get("type") == "message"
            and item.get("role") == "assistant"
            and item.get("status") == "completed",
            "PROVIDER_UNEXPECTED_OUTPUT",
            "AI trả về loại nội dung không được phép.",
            422,
        )
        for part in item.get("content", []):
            require(isinstance(part, dict), "PROVIDER_INVALID_OUTPUT", "Nội dung AI không hợp lệ.", 422)
            if part.get("type") == "refusal":
                raise DomainError(
                    "PROVIDER_REFUSAL", "AI từ chối yêu cầu này. Hãy kiểm tra nguồn hoặc sửa yêu cầu.", 422
                )
            require(
                part.get("type") == "output_text" and isinstance(part.get("text"), str),
                "PROVIDER_UNEXPECTED_OUTPUT",
                "AI trả về loại nội dung không được phép.",
                422,
            )
            texts.append(part["text"])
    require(
        len(texts) == 1, "PROVIDER_INVALID_OUTPUT", "AI chưa trả về một kết quả có cấu trúc duy nhất.", 422
    )
    try:
        content = json.loads(texts[0])
        expected = {"verdicts"} if operation == "VERIFY" else {"candidates", "gap"}
        require(
            isinstance(content, dict) and set(content) == expected,
            "PROVIDER_INVALID_OUTPUT",
            "Các trường kết quả AI không khớp hợp đồng.",
            422,
        )
        usage = response["usage"]
        require(
            isinstance(response.get("model"), str)
            and isinstance(usage, dict)
            and type(usage.get("input_tokens")) is int
            and type(usage.get("output_tokens")) is int,
            "PROVIDER_INVALID_OUTPUT",
            "Thiếu danh tính mô hình hoặc số liệu token.",
            422,
        )
        return {
            **content,
            "model_version": response["model"],
            "input_tokens": usage["input_tokens"],
            "output_tokens": usage["output_tokens"],
        }
    except (ValueError, TypeError, KeyError) as exc:
        raise DomainError("PROVIDER_INVALID_OUTPUT", "Không đọc được kết quả AI có cấu trúc.", 422) from exc
