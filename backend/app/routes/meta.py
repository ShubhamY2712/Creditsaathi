"""Form field list, served from ml/artifacts/features.json as is."""
from fastapi import APIRouter

from ..scoring import FEATURES

router = APIRouter(tags=["meta"])


@router.get("/meta/fields")
def fields():
    return FEATURES
