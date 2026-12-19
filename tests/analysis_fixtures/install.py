"""테스트와 계약 예시 생성을 위한 분석 결과 고정값."""

from contextlib import ExitStack, contextmanager
from unittest.mock import patch

from app.agents import document, plan, review, temporal
from tests.analysis_fixtures.document import mock_inspection, mock_supplement
from tests.analysis_fixtures.plan import mock_plan
from tests.analysis_fixtures.review import mock_review
from tests.analysis_fixtures.temporal import mock_temporal


@contextmanager
def use_analysis_fixtures():
    async def review_analysis(req, settings):
        return mock_review(req)

    async def temporal_analysis(req, settings):
        return mock_temporal(req)

    async def plan_analysis(req, settings):
        return mock_plan(req)

    async def supplement_draft(req, settings):
        return mock_supplement(req)

    async def inspection_draft(req, settings, unconfirmed):
        return mock_inspection(req)

    with ExitStack() as stack:
        stack.enter_context(patch.object(review, "_analyze_live", review_analysis))
        stack.enter_context(patch.object(temporal, "_analyze_live", temporal_analysis))
        stack.enter_context(patch.object(plan, "_analyze_live", plan_analysis))
        stack.enter_context(patch.object(document, "_supplement_live", supplement_draft))
        stack.enter_context(patch.object(document, "_inspection_live", inspection_draft))
        yield
