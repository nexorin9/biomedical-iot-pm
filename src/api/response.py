"""统一JSON响应格式化模块。"""

from typing import Any, Optional


def success_response(data: Any, message: Optional[str] = None) -> dict:
    """生成成功响应的标准格式。

    Args:
        data: 响应数据。
        message: 可选的提示信息。

    Returns:
        标准化的成功响应字典。
    """
    response = {
        "success": True,
        "data": data,
    }
    if message:
        response["message"] = message
    return response


def error_response(message: str, code: Optional[str] = None, details: Optional[Any] = None) -> dict:
    """生成错误响应的标准格式。

    Args:
        message: 错误信息。
        code: 可选的错误代码。
        details: 可选的详细错误信息。

    Returns:
        标准化的错误响应字典。
    """
    response = {
        "success": False,
        "error": {
            "message": message,
        },
    }
    if code:
        response["error"]["code"] = code
    if details:
        response["error"]["details"] = details
    return response


def paginated_response(
    data: list,
    total: int,
    page: int = 1,
    page_size: int = 20,
    message: Optional[str] = None,
) -> dict:
    """生成分页响应的标准格式。

    Args:
        data: 当前页的数据列表。
        total: 总记录数。
        page: 当前页码（从1开始）。
        page_size: 每页记录数。
        message: 可选的提示信息。

    Returns:
        标准化的分页响应字典。
    """
    total_pages = (total + page_size - 1) // page_size if page_size > 0 else 0

    response = {
        "success": True,
        "data": data,
        "pagination": {
            "total": total,
            "page": page,
            "page_size": page_size,
            "total_pages": total_pages,
            "has_next": page < total_pages,
            "has_prev": page > 1,
        },
    }
    if message:
        response["message"] = message
    return response
