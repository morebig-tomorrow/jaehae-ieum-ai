"""테스트와 계약 예시 생성을 위한 분석 결과 고정값."""

from contextlib import ExitStack, contextmanager
from unittest.mock import patch

from app.agents import document, fruit_count, photo_analysis, plan, review
from tests.analysis_fixtures.document import mock_inspection
from tests.analysis_fixtures.fruit_count import mock_count
from tests.analysis_fixtures.plan import mock_plan
from tests.analysis_fixtures.review import mock_photo_analysis, mock_review_summary


@contextmanager
def use_analysis_fixtures():
    async def photo(report, e, settings):
        return mock_photo_analysis(report, e)

    async def summary(req, photos, missing, settings):
        return mock_review_summary(req, photos, missing)

    async def plan_analysis(req, settings):
        return mock_plan(req)

    async def inspection_draft(req, settings, unconfirmed):
        return mock_inspection(req)

    async def count(req, p, settings):
        return mock_count(p)

    with ExitStack() as stack:
        stack.enter_context(patch.object(fruit_count, "_count_live", count))
        stack.enter_context(patch.object(photo_analysis, "_analyze_live", photo))
        stack.enter_context(patch.object(review, "_summarize_live", summary))
        stack.enter_context(patch.object(plan, "_analyze_live", plan_analysis))
        stack.enter_context(patch.object(document, "_inspection_live", inspection_draft))
        yield


def mock_review_result(req):
    """고정 분석값으로 /ai/review 결과를 만든다. plan 요청 예시와 테스트에 쓴다."""
    import asyncio

    from app.config import Settings

    with use_analysis_fixtures():
        result, _ = asyncio.run(review.run(req, Settings(_env_file=None)))
    return result
