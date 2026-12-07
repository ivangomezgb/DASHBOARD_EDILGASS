from rest_framework.views import exception_handler


def _flatten_error(data) -> str:
    if isinstance(data, dict):
        if "detail" in data and isinstance(data["detail"], str):
            return data["detail"]
        parts = []
        for k, v in data.items():
            msg = _flatten_error(v)
            if k in ("non_field_errors", "detail"):
                parts.append(msg)
            else:
                parts.append(f"{k}: {msg}")
        return " | ".join(parts) if parts else "Error de validación."
    if isinstance(data, list):
        return "; ".join(_flatten_error(item) for item in data)
    return str(data)


def custom_exception_handler(exc, context):
    """Ensure DRF error responses always include a readable string 'detail' key."""
    response = exception_handler(exc, context)
    if response is not None and isinstance(response.data, dict):
        if "detail" not in response.data:
            response.data = {"detail": _flatten_error(response.data), "errors": response.data}
        else:
            response.data["detail"] = str(response.data["detail"])
    elif response is not None and isinstance(response.data, list):
        response.data = {"detail": _flatten_error(response.data)}
    return response
