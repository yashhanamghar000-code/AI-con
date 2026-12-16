# -*- coding: utf-8 -*-
from fastapi import APIRouter, Depends, HTTPException, Query
from typing import Optional
from admiro_backend.api.dependencies import get_cutoff_service, get_resolver_service, require_subscription

router = APIRouter(prefix="/api/colleges", tags=["Colleges & Cutoffs"], dependencies=[Depends(require_subscription)])


@router.get("/search")
def search_colleges(
    branch: Optional[str] = Query(None),
    category: Optional[str] = Query(None),
    min_percentile: Optional[float] = Query(None),
    max_percentile: Optional[float] = Query(None),
    location: Optional[str] = Query(None),
    percentile: Optional[float] = Query(None),
    query: Optional[str] = Query(None),
    limit: int = Query(15, ge=1, le=100),
    cutoff_service=Depends(get_cutoff_service),
    resolver_service=Depends(get_resolver_service)
):
    if min_percentile is not None or max_percentile is not None or branch or location or percentile is not None:
        results = cutoff_service.search_cutoffs(
            branch=branch,
            category=category or "GOPENS",
            min_percentile=min_percentile,
            max_percentile=max_percentile,
            location=location,
            percentile=percentile,
            limit=limit
        )
        return {
            "success": True,
            "mode": "cutoffs",
            "total": len(results),
            "results": results
        }

    if query:
        matches = resolver_service.search_directory(query=query, limit=limit)
        return {
            "success": True,
            "mode": "directory",
            "total": len(matches),
            "results": matches
        }

    return {
        "success": True,
        "mode": "empty",
        "total": 0,
        "results": []
    }


@router.get("/compare")
def compare_colleges(
    codes: str = Query(..., max_length=200, description="Comma-separated DTE institute codes (max 10)"),
    category: Optional[str] = Query("GOPENS"),
    branch: Optional[str] = Query("Computer"),
    percentile: Optional[float] = Query(None),
    cutoff_service=Depends(get_cutoff_service)
):
    code_list = [c.strip() for c in codes.split(",") if c.strip()][:10]
    if not code_list:
        raise HTTPException(status_code=400, detail="Provide at least one institute code in 'codes'.")
    items = cutoff_service.compare_colleges(
        codes=code_list,
        category=category,
        branch=branch,
        percentile=percentile,
    )
    return {
        "success": True,
        "total": len(items),
        "results": items,
    }


@router.get("/{institute_code}")
def get_college_details(
    institute_code: str,
    category: Optional[str] = Query("GOPENS"),
    percentile: Optional[float] = Query(None),
    cutoff_service=Depends(get_cutoff_service)
):
    detail = cutoff_service.get_college_detail(
        institute_code=institute_code,
        category=category,
        percentile=percentile,
    )
    if not detail:
        raise HTTPException(status_code=404, detail=f"Institute '{institute_code}' not found in cutoff index.")
    return {
        "success": True,
        "college": detail,
    }
