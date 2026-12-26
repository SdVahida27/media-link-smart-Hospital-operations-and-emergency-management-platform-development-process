
import heapq

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select

from app.core.auth import get_current_user
from app.core.database import DBSessionDep
from app.models.hospital_location import HospitalLocation
from app.models.hospital_navigation_path import HospitalNavigationPath

router = APIRouter(
    prefix="/api/hospital-navigation",
    tags=["Hospital Indoor Navigation"],
)


@router.get("/paths")
async def get_navigation_paths(
    db: DBSessionDep,
    current_user=Depends(get_current_user),
):
    query = select(HospitalNavigationPath).where(
        HospitalNavigationPath.is_active.is_(True)
    )

    if current_user.role_id != 1:
        if not current_user.hospital_id:
            raise HTTPException(
                status_code=403,
                detail="User is not associated with a hospital",
            )

        query = query.where(
            HospitalNavigationPath.hospital_id
            == current_user.hospital_id
        )

    result = await db.execute(query)
    paths = result.scalars().all()

    response = []

    for path in paths:
        locations_result = await db.execute(
            select(HospitalLocation).where(
                HospitalLocation.id.in_(
                    [path.from_location_id, path.to_location_id]
                ),
                HospitalLocation.hospital_id == path.hospital_id,
                HospitalLocation.is_active.is_(True),
            )
        )
        locations = {
            location.id: location
            for location in locations_result.scalars().all()
        }

        source = locations.get(path.from_location_id)
        destination = locations.get(path.to_location_id)

        if source is None or destination is None:
            continue

        response.append(
            {
                "id": path.id,
                "hospital_id": path.hospital_id,
                "from_location_id": source.id,
                "from_location": source.name,
                "to_location_id": destination.id,
                "to_location": destination.name,
                "distance": path.distance,
                "path_type": path.path_type,
                "is_accessible": path.is_accessible,
            }
        )

    return {"paths": response}


@router.get("/shortest-path")
async def get_shortest_path(
    from_location_id: int,
    to_location_id: int,
    db: DBSessionDep,
    accessible_only: bool = False,
    current_user=Depends(get_current_user),
):
    if from_location_id == to_location_id:
        raise HTTPException(
            status_code=400,
            detail="Start and destination locations must be different",
        )

    # Load active locations that the current user is allowed to access.
    locations_query = select(HospitalLocation).where(
        HospitalLocation.is_active.is_(True)
    )

    if current_user.role_id != 1:
        if not current_user.hospital_id:
            raise HTTPException(
                status_code=403,
                detail="User is not associated with a hospital",
            )

        locations_query = locations_query.where(
            HospitalLocation.hospital_id == current_user.hospital_id
        )

    locations_result = await db.execute(locations_query)
    locations = {
        location.id: location
        for location in locations_result.scalars().all()
    }

    start = locations.get(from_location_id)
    destination = locations.get(to_location_id)

    if start is None or destination is None:
        raise HTTPException(
            status_code=404,
            detail="Start or destination location was not found in your hospital",
        )

    if start.hospital_id != destination.hospital_id:
        raise HTTPException(
            status_code=400,
            detail="Locations must belong to the same hospital",
        )

    # Load active paths belonging to that hospital.
    paths_query = select(HospitalNavigationPath).where(
        HospitalNavigationPath.hospital_id == start.hospital_id,
        HospitalNavigationPath.is_active.is_(True),
    )

    if accessible_only:
        paths_query = paths_query.where(
            HospitalNavigationPath.is_accessible.is_(True)
        )

    paths_result = await db.execute(paths_query)
    paths = paths_result.scalars().all()

    # Build a directed graph from the database paths.
    graph = {location_id: [] for location_id in locations}

    for path in paths:
        if (
            path.from_location_id in locations
            and path.to_location_id in locations
        ):
            graph[path.from_location_id].append(
                {
                    "to": path.to_location_id,
                    "distance": float(path.distance),
                    "path_type": path.path_type,
                    "path_id": path.id,
                    "is_accessible": path.is_accessible,
                }
            )

    # Dijkstra shortest-path algorithm.
    distances = {location_id: float("inf") for location_id in graph}
    previous = {}
    distances[from_location_id] = 0

    queue = [(0, from_location_id)]

    while queue:
        current_distance, current_id = heapq.heappop(queue)

        if current_distance > distances[current_id]:
            continue

        if current_id == to_location_id:
            break

        for edge in graph[current_id]:
            next_id = edge["to"]
            new_distance = current_distance + edge["distance"]

            if new_distance < distances[next_id]:
                distances[next_id] = new_distance
                previous[next_id] = (current_id, edge)
                heapq.heappush(queue, (new_distance, next_id))

    if distances[to_location_id] == float("inf"):
        raise HTTPException(
            status_code=404,
            detail="No route found between these locations",
        )

    # Reconstruct route from destination back to start.
    route_edges = []
    current_id = to_location_id

    while current_id != from_location_id:
        previous_step = previous.get(current_id)

        if previous_step is None:
            raise HTTPException(
                status_code=500,
                detail="Unable to reconstruct the route",
            )

        previous_id, edge = previous_step
        route_edges.append(edge)
        current_id = previous_id

    route_edges.reverse()

    route_locations = [start]
    for edge in route_edges:
        route_locations.append(locations[edge["to"]])

    return {
        "hospital_id": start.hospital_id,
        "from_location_id": start.id,
        "from_location": start.name,
        "to_location_id": destination.id,
        "to_location": destination.name,
        "total_distance": distances[to_location_id],
        "accessible_only": accessible_only,
        "route": [
            {
                "location_id": location.id,
                "location_name": location.name,
            }
            for location in route_locations
        ],
        "steps": [
            {
                "path_id": edge["path_id"],
                "from_location": locations[
                    route_locations[index].id
                ].name,
                "to_location": locations[edge["to"]].name,
                "distance": edge["distance"],
                "path_type": edge["path_type"],
                "is_accessible": edge["is_accessible"],
            }
            for index, edge in enumerate(route_edges)
        ],
    }
