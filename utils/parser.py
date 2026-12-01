import json
import re


def _split_parameters(parameters_text):
    """Split commas that separate parameters, not commas inside arrays or strings."""
    parts = []
    start = 0
    bracket_depth = 0
    in_string = False
    escaped = False

    for index, character in enumerate(parameters_text):
        if in_string:
            if escaped:
                escaped = False
            elif character == "\\":
                escaped = True
            elif character == '"':
                in_string = False
        elif character == '"':
            in_string = True
        elif character == "[":
            bracket_depth += 1
        elif character == "]":
            bracket_depth -= 1
            if bracket_depth < 0:
                raise ValueError("Malformed function-call parameters")
        elif character == "," and bracket_depth == 0:
            parts.append(parameters_text[start:index].strip())
            start = index + 1

    if in_string or bracket_depth != 0:
        raise ValueError("Malformed function-call parameters")

    parts.append(parameters_text[start:].strip())
    return parts


def _parse_value(value):
    value = value.strip()
    if not value:
        raise ValueError("Function-call parameter values cannot be empty")

    if value.startswith("["):
        return parse_array_parameter(value)
    if value.startswith('"'):
        try:
            parsed = json.loads(value)
        except json.JSONDecodeError as error:
            raise ValueError("Malformed quoted function-call parameter") from error
        if not isinstance(parsed, str):
            raise ValueError("Quoted function-call parameters must be strings")
        return parsed
    if re.fullmatch(r"-?\d+", value):
        return int(value)
    if re.fullmatch(r"-?(?:\d+\.\d*|\.\d+)", value):
        return float(value)
    return value


def parse_function_call(text):
    """
    Parse a complete CALL_FUNCTION response.

    Returns (None, None) when the response is conversational. Malformed function
    calls raise ValueError rather than being mistaken for conversational text.
    """
    if not isinstance(text, str):
        return None, None

    content = text.strip()
    if not content.startswith("CALL_FUNCTION:"):
        return None, None

    match = re.fullmatch(r"CALL_FUNCTION:([A-Za-z_]\w*):(.*)", content, re.DOTALL)
    if not match:
        raise ValueError("Malformed function call")

    function_name, parameters_text = match.groups()
    parameters = {}
    if not parameters_text.strip():
        return function_name, parameters

    for part in _split_parameters(parameters_text):
        if "=" not in part:
            raise ValueError(f"Malformed function-call parameter: {part}")
        name, value = part.split("=", 1)
        name = name.strip()
        if not re.fullmatch(r"[A-Za-z_]\w*", name):
            raise ValueError(f"Invalid function-call parameter name: {name}")
        if name in parameters:
            raise ValueError(f"Duplicate function-call parameter: {name}")
        parameters[name] = _parse_value(value)

    return function_name, parameters


def parse_array_parameter(param_str):
    """Parse a JSON array parameter containing strings."""
    if isinstance(param_str, list):
        parsed = param_str
    elif isinstance(param_str, str):
        try:
            parsed = json.loads(param_str.strip())
        except json.JSONDecodeError as error:
            raise ValueError("Array parameters must use valid JSON array syntax") from error
    else:
        raise ValueError("Array parameters must be JSON arrays")

    if not isinstance(parsed, list) or not all(isinstance(item, str) for item in parsed):
        raise ValueError("Array parameters must contain only strings")
    return parsed
