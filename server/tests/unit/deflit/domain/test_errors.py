from typing import get_args

from deflit.domain.errors import (
    DictionaryIntegrityError,
    DomainError,
    ErrorCode,
    LemmaNotFoundError,
    RateLimitedError,
)


def test_error_codes_match_functional_design() -> None:
    # 機能設計書「エラーの分類」のエラーコード
    assert set(get_args(ErrorCode)) == {
        "TEXT_EMPTY",
        "TEXT_TOO_LONG",
        "INVALID_DEPTH",
        "INVALID_REQUEST",
        "LEMMA_NOT_FOUND",
        "PAYLOAD_TOO_LARGE",
        "RATE_LIMITED",
        "SERVICE_STARTING",
        "INTERNAL_ERROR",
    }


def test_domain_errors_have_codes() -> None:
    assert issubclass(LemmaNotFoundError, DomainError)
    assert LemmaNotFoundError.code == "LEMMA_NOT_FOUND"
    assert RateLimitedError.code == "RATE_LIMITED"


def test_rate_limited_error_keeps_retry_after() -> None:
    error = RateLimitedError(retry_after=5)
    assert error.retry_after == 5
    assert str(error) == "retry after 5s"


def test_dictionary_integrity_error_message_has_identifier_only() -> None:
    # Given / When
    error = DictionaryIntegrityError("02121620-n")

    # Then: HTTPのエラーにはならない(DomainError ではない)。メッセージは識別子と種類だけ
    assert not isinstance(error, DomainError)
    assert error.identifier == "02121620-n"
    assert str(error) == "概念 02121620-n が変換用辞書にありません"
    assert (
        str(DictionaryIntegrityError("12", kind="見出し語"))
        == "見出し語 12 が変換用辞書にありません"
    )
