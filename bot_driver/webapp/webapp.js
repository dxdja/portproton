// Таксометр для водителя на Яндекс.Картах
let map, routeLine, watchId, startTime, distance = 0, lastCoords = null;

function initDriverMap() {
    ymaps.ready(function () {
        map = new ymaps.Map("map", {
            center: [25.2048, 55.2708],
            zoom: 12
        });
        document.getElementById("startRide").onclick = startRide;
        document.getElementById("stopRide").onclick = stopRide;
    });
}

function startRide() {
    distance = 0;
    lastCoords = null;
    startTime = Date.now();
    if (routeLine) {
        map.geoObjects.remove(routeLine);
    }
    routeLine = new ymaps.Polyline([], {}, { strokeColor: '#0000FF', strokeWidth: 4 });
    map.geoObjects.add(routeLine);
    if (navigator.geolocation) {
        watchId = navigator.geolocation.watchPosition(onPosition, null, { enableHighAccuracy: true });
    }
    document.getElementById("info").innerText = "Поездка началась...";
}

function stopRide() {
    if (watchId) {
        navigator.geolocation.clearWatch(watchId);
    }
    let duration = (Date.now() - startTime) / 1000; // в секундах
    let price = calculatePrice(distance, duration);
    document.getElementById("info").innerText = `Поездка завершена!\nДистанция: ${distance.toFixed(2)} км\nВремя: ${Math.round(duration/60)} мин\nСтоимость: ${price} AED`;
}

function onPosition(pos) {
    const lat = pos.coords.latitude;
    const lng = pos.coords.longitude;
    const coords = [lat, lng];
    if (lastCoords) {
        let segment = ymaps.coordSystem.geo.getDistance(lastCoords, coords) / 1000; // в км
        distance += segment;
    }
    lastCoords = coords;
    let points = routeLine.geometry.getCoordinates();
    points.push(coords);
    routeLine.geometry.setCoordinates(points);
    map.setCenter(coords);
    document.getElementById("info").innerText = `Текущая дистанция: ${distance.toFixed(2)} км`;
}

function calculatePrice(dist, dur) {
    // Пример: 10 AED за посадку + 2 AED/км + 0.5 AED/мин
    return Math.round(10 + dist * 2 + (dur / 60) * 0.5);
}

document.addEventListener("DOMContentLoaded", () => {
    initDriverMap();
});
