"""테스트와 계약 예시 생성을 위한 분석 결과 고정값."""

from contextlib import ExitStack, contextmanager
from unittest.mock import patch

from app.agents import document, photo_check, plan, review
from tests.analysis_fixtures.document import mock_inspection
from tests.analysis_fixtures.photo_check import mock_photo_check
from tests.analysis_fixtures.plan import mock_plan
from tests.analysis_fixtures.review import mock_review


@contextmanager
def use_analysis_fixtures():
    async def review_analysis(req, settings):
        return mock_review(req)

    async def photo_check_analysis(req, settings):
        return mock_photo_check(req)

    async def plan_analysis(req, settings):
        return mock_plan(req)

    async def inspection_draft(req, settings, unconfirmed):
        return mock_inspection(req)

    with ExitStack() as stack:
        stack.enter_context(patch.object(review, "_analyze_live", review_analysis))
        stack.enter_context(patch.object(photo_check, "_analyze_live", photo_check_analysis))
        stack.enter_context(patch.object(plan, "_analyze_live", plan_analysis))
        stack.enter_context(patch.object(document, "_inspection_live", inspection_draft))
        yield
