"""No approvals in these tests have force outside the disposable synthetic cases."""

from datetime import UTC, datetime

import pytest

from andaaz.clearance import Asset, Destination, Review, authorize
from andaaz.v1_run import Consent

SOURCE = "1" * 64
PROOF = "2" * 64
REFERENCE = "separate-permission"
MEDIA = "3" * 64
TEXT = "4" * 64


def example() -> Destination:
    return Destination(
        version="demo-v1",
        purpose="site",
        source=SOURCE,
        proof=PROOF,
        voice=True,
        face=True,
        region=None,
        provider=None,
        assets=(
            Asset(name="gallery/index.json", size=10, digest=TEXT),
            Asset(name="media/movie.webm", size=125, digest=MEDIA),
        ),
    )


def permission() -> Consent:
    return Consent(
        consent_ref=REFERENCE,
        adult_confirmed=True,
        local_processing=True,
        cloud_processing=False,
        cloud_region=None,
        cloud_provider=None,
        public_site=True,
        competition_video=False,
        face_allowed=True,
        voice_allowed=True,
        approved_asset_sha256=(SOURCE, TEXT, MEDIA),
        recorded_at=datetime(2026, 1, 2, tzinfo=UTC),
        withdrawn=False,
    )


def accepted(d: Destination, consent: Consent) -> Review:
    return Review(reviewed=True, consent=consent, review_key=d.review_key(consent))


@pytest.mark.parametrize(
    "field",
    [
        "withdrawn",
        "adult_confirmed",
        "local_processing",
        "public_site",
        "face_allowed",
        "voice_allowed",
        "consent_ref",
        "approved_asset_sha256",
    ],
)
def test_each_negative_scope_blocks_even_a_matching_review(field: str) -> None:
    d = example()
    change: object = field == "withdrawn"
    if field == "consent_ref":
        change = "other"
    if field == "approved_asset_sha256":
        change = (SOURCE, TEXT)
    c = permission().model_copy(update={field: change})
    with pytest.raises(ValueError):
        authorize(d, accepted(d, c), REFERENCE)


def test_review_is_bound_to_consent_and_versioned_derivatives() -> None:
    d, c = example(), permission()
    good = accepted(d, c)
    authorize(d, good, REFERENCE)
    with pytest.raises(ValueError):
        authorize(d, None, REFERENCE)
    for patch in (
        {"reviewed": False},
        {"review_key": "a" * 64},
        {"consent": c.model_copy(update={"competition_video": True})},
    ):
        with pytest.raises(ValueError):
            authorize(d, good.model_copy(update=patch), REFERENCE)
    for change in (
        {"version": "v2"},
        {"proof": "a" * 64},
        {"source": "f" * 64},
        {"assets": d.assets[:1]},
        {"voice": False},
    ):
        with pytest.raises(ValueError):
            authorize(d.model_copy(update=change), good, REFERENCE)
    for changes in (dict(name="gallery/copy.json"), dict(digest=MEDIA), dict(size=11)):
        different = d.model_copy(
            update={"assets": (d.assets[0].model_copy(update=changes), d.assets[1])}
        )
        with pytest.raises(ValueError):
            authorize(different, good, REFERENCE)


def test_scope_cannot_cross_audience_or_region() -> None:
    d, c = example(), permission()
    film = d.model_copy(update={"purpose": "competition"})
    cloud = d.model_copy(
        update={"purpose": "provider", "provider": "example", "region": "us-east-1"}
    )
    for scope in (film, cloud):
        with pytest.raises(ValueError):
            authorize(scope, accepted(scope, c), REFERENCE)
    c = c.model_copy(
        update={
            "competition_video": True,
            "cloud_processing": True,
            "cloud_provider": "example",
            "cloud_region": "us-east-1",
            "public_site": False,
        }
    )
    for scope in (film, cloud):
        authorize(scope, accepted(scope, c), REFERENCE)
    for wrong in (
        d,
        cloud.model_copy(update={"provider": "other"}),
        cloud.model_copy(update={"region": "us-west-2"}),
    ):
        with pytest.raises(ValueError):
            authorize(wrong, accepted(wrong, c), REFERENCE)


@pytest.mark.parametrize(
    "name",
    [
        "private/x",
        "/a.jpg",
        "a/../x",
        "a/b?key=123",
        "a/b#f",
        "a\\b",
        "a//b",
        "a/.secret",
        "a/%2e%2e/x",
        "https://invalid/video",
    ],
)
def test_approval_contains_only_public_asset_names(name: str) -> None:
    with pytest.raises(ValueError):
        Asset(name=name, size=100, digest=MEDIA)


def test_duplicate_paths_and_incomplete_provider_scope_rejected() -> None:
    d = example()
    colliding = Asset(name="gallery/INDEX.json", size=10, digest=MEDIA)
    for patch in (
        dict(assets=(d.assets[0], colliding)),
        dict(assets=()),
        dict(region="here"),
        dict(provider="example"),
        dict(purpose="provider"),
    ):
        with pytest.raises(ValueError):
            Destination.model_validate(d.model_dump() | patch)
