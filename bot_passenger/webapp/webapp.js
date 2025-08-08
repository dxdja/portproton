let map, fromPlacemark, toPlacemark;

function initMap() {
    ymaps.ready(function () {
        map = new ymaps.Map("map", {
            center: [25.2048, 55.2708], // Дубай, ОАЭ
            zoom: 11
        });

        // Определение местоположения пользователя
        if (navigator.geolocation) {
            navigator.geolocation.getCurrentPosition(function (position) {
                const lat = position.coords.latitude;
                const lng = position.coords.longitude;
                map.setCenter([lat, lng], 15);
                fromPlacemark = new ymaps.Placemark([lat, lng], { balloonContent: 'Вы здесь' }, { preset: 'islands#blueDotIcon' });
                map.geoObjects.add(fromPlacemark);
                // Обратное геокодирование
                ymaps.geocode([lat, lng]).then(function (res) {
                    let firstGeoObject = res.geoObjects.get(0);
                    if (firstGeoObject) {
                        document.getElementById("from").value = firstGeoObject.getAddressLine();
                    }
                });
            });
        }

        // Клик по карте для выбора точки назначения
        map.events.add('click', function (e) {
            let coords = e.get('coords');
            if (toPlacemark) {
                map.geoObjects.remove(toPlacemark);
            }
            toPlacemark = new ymaps.Placemark(coords, { balloonContent: 'Точка назначения' }, { preset: 'islands#redIcon' });
            map.geoObjects.add(toPlacemark);
            ymaps.geocode(coords).then(function (res) {
                let firstGeoObject = res.geoObjects.get(0);
                if (firstGeoObject) {
                    document.getElementById("to").value = firstGeoObject.getAddressLine();
                }
            });
        });
    });
}

// Инициализация карты при загрузке страницы
document.addEventListener("DOMContentLoaded", () => {
    initMap();
    // Попробуем получить номер телефона из Telegram WebApp API
    let phone = "";
    if (window.Telegram && Telegram.WebApp && Telegram.WebApp.initDataUnsafe && Telegram.WebApp.initDataUnsafe.user) {
        phone = Telegram.WebApp.initDataUnsafe.user.phone_number || "";
    }
    document.getElementById("send").onclick = () => {
        const from = document.getElementById("from").value;
        const to = document.getElementById("to").value;
        if (!from || !to) {
            alert("Заполните оба поля!");
            return;
        }
        // Отправка данных в Telegram WebApp
        if (window.Telegram && Telegram.WebApp) {
            Telegram.WebApp.sendData(JSON.stringify({ from, to, phone }));
        } else {
            alert("WebApp доступен только из Telegram");
        }
    };
});

document.addEventListener("DOMContentLoaded", () => {
    // Попробуем получить номер телефона из Telegram WebApp API
    let phone = "";
    if (window.Telegram && Telegram.WebApp && Telegram.WebApp.initDataUnsafe && Telegram.WebApp.initDataUnsafe.user) {
        phone = Telegram.WebApp.initDataUnsafe.user.phone_number || "";
    }
    document.getElementById("send").onclick = () => {
        const from = document.getElementById("from").value;
        const to = document.getElementById("to").value;
        if (!from || !to) {
            alert("Заполните оба поля!");
            return;
        }
        // Отправка данных в Telegram WebApp
        if (window.Telegram && Telegram.WebApp) {
            Telegram.WebApp.sendData(JSON.stringify({ from, to, phone }));
        } else {
            alert("WebApp доступен только из Telegram");
        }
    };
});
