from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Dict, Iterable, List, Optional


@dataclass
class GarminActivity:
    file_name: str
    sport: str
    start_time: Optional[datetime]
    duration_seconds: float
    distance_meters: float
    avg_heart_rate: Optional[float]
    avg_power: Optional[float]
    total_ascent_meters: Optional[float]

    @property
    def distance_km(self) -> float:
        return self.distance_meters / 1000.0 if self.distance_meters else 0.0

    @property
    def duration_hours(self) -> float:
        return self.duration_seconds / 3600.0 if self.duration_seconds else 0.0

    @property
    def avg_speed_kmh(self) -> Optional[float]:
        if self.duration_seconds and self.distance_meters:
            return (self.distance_meters / 1000.0) / (self.duration_seconds / 3600.0)
        return None

    @property
    def avg_pace_min_per_km(self) -> Optional[float]:
        if self.duration_seconds and self.distance_meters:
            return (self.duration_seconds / 60.0) / (self.distance_meters / 1000.0)
        return None


@dataclass
class GarminAnalysisResult:
    summary: Dict
    weekly: List[Dict]
    monthly: List[Dict]
    activities: List[Dict]


def _normalize_sport(value: Optional[str]) -> str:
    if not value:
        return "Unknown"
    return str(value).replace("_", " ").strip().title()


def _parse_datetime(value: Optional[str]) -> Optional[datetime]:
    if not value:
        return None
    if isinstance(value, datetime):
        return value
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None


def activities_from_api(activity_items: Iterable[Dict]) -> List[GarminActivity]:
    activities: List[GarminActivity] = []
    for item in activity_items:
        activity_name = item.get("activityName") or item.get("name") or "Activity"
        activity_type = item.get("activityType", {}) or {}
        sport = _normalize_sport(activity_type.get("typeKey") or item.get("activityTypeName"))
        start_time = _parse_datetime(item.get("startTimeLocal") or item.get("startTimeGMT"))

        duration_seconds = float(item.get("duration") or item.get("movingDuration") or 0)
        distance_meters = float(item.get("distance") or 0)
        avg_heart_rate = item.get("averageHR") or item.get("avgHr")
        avg_power = item.get("avgPower") or item.get("averagePower")
        total_ascent = item.get("elevationGain") or item.get("totalElevationGain")

        activities.append(
            GarminActivity(
                file_name=activity_name,
                sport=sport,
                start_time=start_time,
                duration_seconds=duration_seconds,
                distance_meters=distance_meters,
                avg_heart_rate=float(avg_heart_rate) if avg_heart_rate is not None else None,
                avg_power=float(avg_power) if avg_power is not None else None,
                total_ascent_meters=float(total_ascent) if total_ascent is not None else None,
            )
        )

    return activities


def analyze_activities(activities: Iterable[GarminActivity]) -> GarminAnalysisResult:
    activities_list = list(activities)

    summary = {
        "activity_count": len(activities_list),
        "total_distance_km": 0.0,
        "total_duration_hours": 0.0,
        "total_ascent_meters": 0.0,
        "sports": [],
    }

    sports: Dict[str, Dict[str, float]] = {}
    weekly: Dict[str, Dict[str, float]] = {}
    monthly: Dict[str, Dict[str, float]] = {}

    for activity in activities_list:
        distance_km = activity.distance_km
        duration_hours = activity.duration_hours
        ascent = activity.total_ascent_meters or 0.0

        summary["total_distance_km"] += distance_km
        summary["total_duration_hours"] += duration_hours
        summary["total_ascent_meters"] += ascent

        sport_bucket = sports.setdefault(activity.sport, {
            "sport": activity.sport,
            "count": 0,
            "distance_km": 0.0,
            "duration_hours": 0.0,
            "ascent_meters": 0.0,
        })
        sport_bucket["count"] += 1
        sport_bucket["distance_km"] += distance_km
        sport_bucket["duration_hours"] += duration_hours
        sport_bucket["ascent_meters"] += ascent

        if activity.start_time:
            week_key = f"{activity.start_time.isocalendar().year}-W{activity.start_time.isocalendar().week:02d}"
            month_key = activity.start_time.strftime("%Y-%m")

            weekly_bucket = weekly.setdefault(week_key, {"week": week_key, "distance_km": 0.0, "duration_hours": 0.0})
            weekly_bucket["distance_km"] += distance_km
            weekly_bucket["duration_hours"] += duration_hours

            monthly_bucket = monthly.setdefault(month_key, {"month": month_key, "distance_km": 0.0, "duration_hours": 0.0})
            monthly_bucket["distance_km"] += distance_km
            monthly_bucket["duration_hours"] += duration_hours

    summary["sports"] = sorted(sports.values(), key=lambda s: s["distance_km"], reverse=True)

    weekly_list = sorted(weekly.values(), key=lambda w: w["week"])
    monthly_list = sorted(monthly.values(), key=lambda m: m["month"])

    activities_payload: List[Dict] = []
    for activity in sorted(activities_list, key=lambda a: a.start_time or datetime.min, reverse=True):
        activities_payload.append({
            "file_name": activity.file_name,
            "sport": activity.sport,
            "start_time": activity.start_time.isoformat() if activity.start_time else None,
            "distance_km": activity.distance_km,
            "duration_hours": activity.duration_hours,
            "avg_speed_kmh": activity.avg_speed_kmh,
            "avg_pace_min_per_km": activity.avg_pace_min_per_km,
            "avg_heart_rate": activity.avg_heart_rate,
            "avg_power": activity.avg_power,
            "total_ascent_meters": activity.total_ascent_meters,
        })

    return GarminAnalysisResult(
        summary=summary,
        weekly=weekly_list,
        monthly=monthly_list,
        activities=activities_payload,
    )
