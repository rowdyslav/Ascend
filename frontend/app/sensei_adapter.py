"""Изолированный адаптер Sensei 0.1.1.post3 для декларативного API-клиента ASCEND.

shortcut: sensei 0.1.1.post3 не содержит py.typed и имеет upstream-дефекты на
Python 3.14 / Pydantic 2.14: потеря Query(alias)/Body(embed=False) после
нормализации FieldInfo, падение _DecoratedResponse.json на JSON-списках,
рекурсивное удаление явных null из Args, вызов raise_for_status до finalize и
непотокобезопасная мутация func.__self__ в Router._get_decorator.
Удалить адаптер после исправления этих дефектов в upstream Sensei.
"""

# pyright: reportMissingTypeStubs=false

from collections.abc import Callable, Mapping
from inspect import Parameter, Signature, isawaitable, signature
from typing import Annotated, Self, TypedDict, TypeGuard, get_args, get_origin, override

from httpx import Client, HTTPError, Response
from pydantic import BaseModel, ValidationError
from sensei import Args, Manager, Router
from sensei._internal._core._endpoint import Endpoint, ResponseModel
from sensei._internal._core._params import Body, Cookie, File, Form, Header, Param, Query
from sensei._internal._core._requester import Requester
from sensei._internal._core._types import CaseConverters, ConverterName, Hooks, Preparer, ResponseFinalizer
from sensei._internal.tools import HTTPMethod, accept_body, identical, split_params
from sensei._utils import format_str, normalize_url, placeholders
from sensei.cases import header_case as to_header_case
from sensei.client.rate_limiter import RateLimiter
from sensei.types import IRateLimit, IRequest

from app.api_types import JsonValue
from app.utils.logger import logger

PARAM_MARKERS = (Body, Cookie, Header, Query, File, Form)

type JsonContainer = dict[str, JsonValue] | list[dict[str, JsonValue]]


class _RequestKwargs(TypedDict, total=False):
    params: dict[str, str | int | float | bool | None]
    data: dict[str, object]
    json: JsonValue
    headers: dict[str, str]
    cookies: dict[str, str]
    files: dict[str, bytes]


class _RequestArgs(_RequestKwargs):
    method: str
    url: str


class ApiError(RuntimeError):
    """Ошибка обращения к API с сообщением, понятным пользователю."""


def _is_list(value: object) -> TypeGuard[list[object]]:
    return isinstance(value, list)


def _is_str_dict(value: object) -> TypeGuard[dict[str, JsonValue]]:
    return isinstance(value, dict)


def _is_dict_list(value: object) -> TypeGuard[list[dict[str, JsonValue]]]:
    return _is_list(value) and all(_is_str_dict(item) for item in value)


def _adapt_json_finalizer(finalizer: Callable[[JsonContainer], object]) -> Callable[[JsonContainer], JsonContainer]:
    def wrapped(value: JsonContainer) -> JsonContainer:
        result: object = finalizer(value)
        if _is_str_dict(result) or _is_dict_list(result):
            return result
        raise ValueError("finalize_json должен возвращать JSON-объект или массив")

    return wrapped


def error_detail(response: Response) -> str:
    fallback = response.text.strip() or f"Ошибка API ({response.status_code})"
    try:
        payload: object = response.json()
    except ValueError:
        return fallback
    if not _is_str_dict(payload):
        return str(payload) if payload else fallback
    detail = payload.get("detail", fallback)
    if _is_str_dict(detail):
        message = detail.get("message")
        return str(message) if message is not None else str(detail)
    if _is_list(detail):
        messages = [str(entry["msg"]) for entry in detail if _is_str_dict(entry) and "msg" in entry]
        return "; ".join(messages) if messages else str(detail)
    return str(detail)


class _ResponseView:
    """Структурная реализация IResponse без падения на JSON-списках."""

    def __init__(
        self, response: Response, case: Callable[[str], str], finalizer: Callable[[JsonContainer], JsonContainer]
    ) -> None:
        self._response = response
        self._case = case
        self._finalizer = finalizer

    def __await__(self) -> None:
        raise TypeError("Синхронный ответ API не поддерживает await")

    def json(self) -> JsonContainer:
        decoded: object = self._response.json()
        if _is_str_dict(decoded):
            return self._finalizer({self._case(k): v for k, v in decoded.items()})
        if _is_dict_list(decoded):
            return self._finalizer(decoded)
        raise ValueError("Ожидался JSON-объект или массив объектов")

    def raise_for_status(self) -> Self:
        self._response.raise_for_status()
        return self

    @property
    def request(self) -> IRequest:
        return self._response.request

    @property
    def text(self) -> str:
        return self._response.text

    @property
    def status_code(self) -> int:
        return self._response.status_code

    @property
    def content(self) -> bytes:
        return self._response.content

    @property
    def headers(self) -> Mapping[str, str]:
        return self._response.headers


def _extract_marker(annotation: object) -> Param | Body | File | Form | None:
    if isinstance(annotation, PARAM_MARKERS):
        return annotation
    if get_origin(annotation) is Annotated:
        return next((meta for meta in get_args(annotation)[1:] if isinstance(meta, PARAM_MARKERS)), None)
    return None


class SafeEndpoint(Endpoint[ResponseModel]):
    """Endpoint, сохраняющий исходные Annotated-маркеры Query/Path/Body."""

    def __init__(
        self,
        path: str,
        method: HTTPMethod,
        /,
        *,
        params: dict[str, object] | None = None,
        response: object = None,
        case_converters: CaseConverters,
    ) -> None:
        names: tuple[ConverterName, ...] = ("query_case", "body_case", "cookie_case", "header_case")
        converters: dict[str, Callable[[str], str]] = {name: case_converters[name] for name in names}
        # shortcut: Endpoint.response в sensei 0.1.1.post3 ошибочно типизирован как
        # type[ResponseModel], хотя принимает и GenericAlias вроде list[APIModel].
        super().__init__(
            path,
            method,
            params=params,
            response=response,  # pyright: ignore[reportArgumentType]
            case_converters=converters,
        )
        self._raw_params = params or {}

    @override
    def _get_init_args(self, params_model: type[BaseModel], **kwargs: object) -> tuple[str, dict[str, object]]:
        path = self.path
        instance = params_model(**kwargs)
        params_all = instance.model_dump(mode="python", by_alias=True)
        params, path_params = split_params(path, params_all)
        fields: dict[str, Param | Body | File | Form] = {}
        for name, field in params_model.model_fields.items():
            if name in path_params:
                continue
            marker = _extract_marker(self._raw_params[name])
            if marker is None:
                marker = Body(embed=False) if accept_body(self.method) else Query()
            if marker.alias is None and field.alias:
                marker.alias = field.alias
            fields[name] = marker
        request_params = self._parser(fields, params)  # pyright: ignore[reportArgumentType]
        return format_str(path, path_params, True), dict(request_params)


class SafeRequester(Requester[ResponseModel]):
    """Синхронный Requester с сохранением null и границей ошибок ApiError."""

    def __init__(
        self,
        client: Client,
        endpoint: SafeEndpoint[ResponseModel],
        *,
        rate_limit: IRateLimit,
        case_converters: CaseConverters,
        response_finalizer: ResponseFinalizer | None = None,
        json_finalizer: Callable[[JsonContainer], object] = identical,
        preparer: Preparer = identical,
    ) -> None:
        self._client = client
        self._endpoint = endpoint
        self._response_finalizer: ResponseFinalizer = response_finalizer or self._finalize
        self._preparer = preparer
        self._rate_limit = rate_limit
        self._response_case: Callable[[str], str] = case_converters["response_case"]
        self._typed_json_finalizer = _adapt_json_finalizer(json_finalizer)

    def __new__(
        cls,
        client: Client,
        endpoint: SafeEndpoint[ResponseModel],
        *,
        rate_limit: IRateLimit,
        case_converters: CaseConverters,
        response_finalizer: ResponseFinalizer | None = None,
        json_finalizer: Callable[[JsonContainer], object] = identical,
        preparer: Preparer = identical,
    ) -> SafeRequester[ResponseModel]:
        return object.__new__(cls)

    def _get_args(self, **kwargs: object) -> _RequestArgs:
        args = self._endpoint.get_args(**kwargs)  # pyright: ignore[reportUnknownMemberType]
        prepared = self._preparer(args)
        if isawaitable(prepared):
            raise ValueError("Асинхронный prepare-хук требует асинхронный маршрут")
        return self._build_request_args(prepared)

    def _call_response_finalizer(self, response: _ResponseView) -> ResponseModel:
        result = self._response_finalizer(response)
        if isawaitable(result):
            raise ValueError("Асинхронный finalize-хук требует асинхронный маршрут")
        return result

    def _build_request_args(self, args: Args) -> _RequestArgs:
        if placeholders(url := args.url):
            raise ValueError(f"Не переданы path-параметры для {url}")
        dumped = BaseModel.model_dump(args, mode="json", exclude={"files"}, by_alias=True)
        request_args: _RequestArgs = {"method": self._endpoint.method, "url": url}
        if params := dumped.get("params"):
            request_args["params"] = params
        if data := dumped.get("data"):
            request_args["data"] = data
        has_body = accept_body(self._endpoint.method) and not data and not args.files
        if "json" in args.model_fields_set or dumped.get("json") or has_body:
            request_args["json"] = dumped.get("json") or {}
        if headers := dumped.get("headers"):
            request_args["headers"] = headers
        if cookies := dumped.get("cookies"):
            request_args["cookies"] = cookies
        if args.files:
            request_args["files"] = args.files
        return request_args

    @override
    def request(self, **kwargs: object) -> ResponseModel:
        args = self._get_args(**kwargs)
        rate_limit = self._rate_limit
        if rate_limit:
            RateLimiter(rate_limit).wait_for_slot()
        method = args["method"]
        url = args["url"]
        request_kwargs: _RequestKwargs = {}
        if "params" in args:
            request_kwargs["params"] = args["params"]
        if "data" in args:
            request_kwargs["data"] = args["data"]
        if "json" in args:
            request_kwargs["json"] = args["json"]
        if "headers" in args:
            request_kwargs["headers"] = args["headers"]
        if "cookies" in args:
            request_kwargs["cookies"] = args["cookies"]
        if "files" in args:
            request_kwargs["files"] = args["files"]
        try:
            response = self._client.request(method, url, **request_kwargs)
        except HTTPError as exc:
            logger.error("API %s %s failed: %s", method, url, exc)
            raise ApiError(f"Нет соединения с API: {exc}") from exc
        logger.info("API %s %s -> %s", method, url, response.status_code)
        if response.status_code >= 400:
            detail = error_detail(response)
            logger.error("API %s %s failed (%s): %s", method, url, response.status_code, detail)
            raise ApiError(detail)
        if response.content:
            try:
                response.json()
            except ValueError as exc:
                logger.error("API %s %s returned non-JSON response", method, url)
                raise ApiError("Сервер API вернул некорректный ответ (не JSON)") from exc
        view = _ResponseView(response, self._response_case, self._typed_json_finalizer)
        try:
            result = self._call_response_finalizer(view)
            self._endpoint.validate_response(result)
        except ValidationError as exc:
            logger.error("API %s %s response validation failed: %s", method, url, exc)
            raise ApiError("Неожиданный формат ответа API") from exc
        return result


class AscendRoute[**P, R]:
    """Типизированный синхронный routed-объект с prepare/finalize хуками."""

    def __init__(
        self,
        path: str,
        method: HTTPMethod,
        router: Router,
        *,
        func: Callable[P, R],
        hooks: Hooks,
        json_finalizer: Callable[[JsonContainer], object] = identical,
        skip_preparer: bool = False,
        skip_finalizer: bool = False,
    ) -> None:
        self.__name__ = getattr(func, "__name__", "route")
        self.__doc__ = getattr(func, "__doc__", None)
        self._path = path
        self._method: HTTPMethod = method
        self._router = router
        self._func = func
        self._hooks = hooks
        self._json_finalizer = json_finalizer
        self._skip_preparer = skip_preparer
        self._skip_finalizer = skip_finalizer

    def prepare(self, func: Preparer | None = None) -> Callable[[Preparer], Preparer] | Preparer:
        def decorator(preparer: Preparer) -> Preparer:
            self._hooks.post_preparer = preparer
            return preparer

        return decorator if func is None else decorator(func)

    def finalize(
        self, func: ResponseFinalizer | None = None
    ) -> Callable[[ResponseFinalizer], ResponseFinalizer] | ResponseFinalizer:
        def decorator(finalizer: ResponseFinalizer) -> ResponseFinalizer:
            self._hooks.response_finalizer = finalizer
            return finalizer

        return decorator if func is None else decorator(func)

    def _make_endpoint(self) -> SafeEndpoint[BaseModel]:
        params: dict[str, object] = {}
        sig = signature(self._func)
        for name, param in sig.parameters.items():
            if param.default is not Parameter.empty:
                params[name] = (param.annotation, param.default)
            else:
                params[name] = param.annotation
        return_type = sig.return_annotation if sig.return_annotation is not Signature.empty else None
        if not Endpoint.is_response_type(return_type) and self._hooks.response_finalizer is None:
            raise ValueError(f"Для типа ответа {return_type!r} требуется finalize-хук")
        return SafeEndpoint[BaseModel](
            self._path,
            self._method,
            params=params,
            response=return_type,
            case_converters=self._hooks.case_converters,
        )

    def __call__(self, *args: P.args, **kwargs: P.kwargs) -> R:
        manager = self._router.manager
        client = manager.get() if manager is not None else None
        if not isinstance(client, Client):
            raise RuntimeError("AscendRouter требует синхронный httpx.Client в Manager")
        if normalize_url(str(client.base_url)) != normalize_url(str(self._router.base_url)):
            raise ValueError("Client base url must be equal to Router base url")
        bound = signature(self._func).bind(*args, **kwargs)
        bound.apply_defaults()
        preparer = identical if self._skip_preparer else self._hooks.post_preparer
        requester = SafeRequester(
            client,
            self._make_endpoint(),
            rate_limit=self._router.rate_limit,
            response_finalizer=self._hooks.response_finalizer,
            json_finalizer=identical if self._skip_finalizer else self._json_finalizer,
            preparer=preparer,
            case_converters=self._hooks.case_converters,
        )
        # shortcut: SafeRequester валидирует ответ через Pydantic ValidationModel по
        # сигнатуре func, но статический TypeVar Sensei не выражает list[APIModel].
        return requester.request(**bound.arguments)  # pyright: ignore[reportReturnType]


class AscendRouter(Router):
    """Роутер Sensei для синхронных функций с типизированными prepare/finalize."""

    def __init__(
        self,
        host: str,
        *,
        manager: Manager,
        prepare_args: Preparer = identical,
        finalize_json: Callable[[JsonContainer], JsonContainer] = identical,
    ) -> None:
        self._manager = manager
        self._host = host
        self._port = None
        self._rate_limit = None
        self._default_case = None
        self._query_case = None
        self._body_case = None
        self._cookie_case = None
        self._header_case = to_header_case
        self._response_case = None
        self._finalize_json = identical
        self._prepare_args = prepare_args
        self._typed_finalize_json = finalize_json

    @override
    def _get_decorator[**P, R](
        self,
        path: str,
        method: HTTPMethod,
        *,
        case_converters: CaseConverters,
        skip_finalizer: bool = False,
        skip_preparer: bool = False,
    ) -> Callable[[Callable[P, R]], AscendRoute[P, R]]:
        def decorator(func: Callable[P, R]) -> AscendRoute[P, R]:
            hooks = Hooks(
                case_converters=case_converters,
                prepare_args=self._prepare_args,
            )
            return AscendRoute(
                path,
                method,
                self,
                func=func,
                hooks=hooks,
                json_finalizer=self._typed_finalize_json,
                skip_preparer=skip_preparer,
                skip_finalizer=skip_finalizer,
            )

        return decorator

    def _verb_decorator[**P, R](
        self,
        path: str,
        method: HTTPMethod,
        *,
        default_case: Callable[[str], str] | None = None,
        query_case: Callable[[str], str] | None = None,
        body_case: Callable[[str], str] | None = None,
        cookie_case: Callable[[str], str] | None = None,
        header_case: Callable[[str], str] | None = None,
        response_case: Callable[[str], str] | None = None,
        skip_finalizer: bool = False,
        skip_preparer: bool = False,
    ) -> Callable[[Callable[P, R]], AscendRoute[P, R]]:
        converters = CaseConverters(
            self,
            default_case=default_case,
            query_case=query_case,
            body_case=body_case,
            cookie_case=cookie_case,
            header_case=header_case,
            response_case=response_case,
        )
        return self._get_decorator(
            path,
            method,
            case_converters=converters,
            skip_finalizer=skip_finalizer,
            skip_preparer=skip_preparer,
        )

    @override
    def get[**P, R](
        self,
        path: str,
        /,
        *,
        default_case: Callable[[str], str] | None = None,
        query_case: Callable[[str], str] | None = None,
        cookie_case: Callable[[str], str] | None = None,
        header_case: Callable[[str], str] | None = None,
        response_case: Callable[[str], str] | None = None,
        skip_finalizer: bool = False,
        skip_preparer: bool = False,
    ) -> Callable[[Callable[P, R]], AscendRoute[P, R]]:
        return self._verb_decorator(
            path,
            "GET",
            default_case=default_case,
            query_case=query_case,
            cookie_case=cookie_case,
            header_case=header_case,
            response_case=response_case,
            skip_finalizer=skip_finalizer,
            skip_preparer=skip_preparer,
        )

    @override
    def post[**P, R](
        self,
        path: str,
        /,
        *,
        default_case: Callable[[str], str] | None = None,
        query_case: Callable[[str], str] | None = None,
        body_case: Callable[[str], str] | None = None,
        cookie_case: Callable[[str], str] | None = None,
        header_case: Callable[[str], str] | None = None,
        response_case: Callable[[str], str] | None = None,
        skip_finalizer: bool = False,
        skip_preparer: bool = False,
    ) -> Callable[[Callable[P, R]], AscendRoute[P, R]]:
        return self._verb_decorator(
            path,
            "POST",
            default_case=default_case,
            query_case=query_case,
            body_case=body_case,
            cookie_case=cookie_case,
            header_case=header_case,
            response_case=response_case,
            skip_finalizer=skip_finalizer,
            skip_preparer=skip_preparer,
        )

    @override
    def put[**P, R](
        self,
        path: str,
        /,
        *,
        default_case: Callable[[str], str] | None = None,
        query_case: Callable[[str], str] | None = None,
        body_case: Callable[[str], str] | None = None,
        cookie_case: Callable[[str], str] | None = None,
        header_case: Callable[[str], str] | None = None,
        response_case: Callable[[str], str] | None = None,
        skip_finalizer: bool = False,
        skip_preparer: bool = False,
    ) -> Callable[[Callable[P, R]], AscendRoute[P, R]]:
        return self._verb_decorator(
            path,
            "PUT",
            default_case=default_case,
            query_case=query_case,
            body_case=body_case,
            cookie_case=cookie_case,
            header_case=header_case,
            response_case=response_case,
            skip_finalizer=skip_finalizer,
            skip_preparer=skip_preparer,
        )

    @override
    def delete[**P, R](
        self,
        path: str,
        /,
        *,
        default_case: Callable[[str], str] | None = None,
        query_case: Callable[[str], str] | None = None,
        cookie_case: Callable[[str], str] | None = None,
        header_case: Callable[[str], str] | None = None,
        response_case: Callable[[str], str] | None = None,
        skip_finalizer: bool = False,
        skip_preparer: bool = False,
    ) -> Callable[[Callable[P, R]], AscendRoute[P, R]]:
        return self._verb_decorator(
            path,
            "DELETE",
            default_case=default_case,
            query_case=query_case,
            cookie_case=cookie_case,
            header_case=header_case,
            response_case=response_case,
            skip_finalizer=skip_finalizer,
            skip_preparer=skip_preparer,
        )
