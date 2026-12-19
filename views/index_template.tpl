<!DOCTYPE html>
<html>

<head>
    <meta http-equiv="cache-control" content="no-cache, no-store, must-revalidate">
    <script src="/static/play.js"></script>
    <link rel="stylesheet" href="https://stackpath.bootstrapcdn.com/bootstrap/4.5.2/css/bootstrap.min.css">
    <link rel="stylesheet" href="/static/styles.css">
</head>

<body class="d-flex flex-column align-items-center">
    <div class="container text-center">
        <p><a href="/settings">Settings</a></p>
        <div class="row justify-content-center">
            % for station in stations:
            <div id="{{station['id']}}"
                class="station-item {{ 'now-playing' if station['name'] == now_playing else '' }}"
                data-station-name="{{station['name']}}"
                onclick="sendPlayReq(this.dataset.stationName, this.id)">
                % if station.get('icon'):
                    <img src="{{station['icon']}}" alt="{{station['name']}}" class="station-icon img-fluid">
                % else:
                    <span class="station-name">{{station['name']}}</span>
                % end
            </div>
            % end
        </div>
        <br>
        <div class="text-center">
            <img src="/static/volume-up.png" alt="volume" class="control-button"
                onclick="changeVolumeLevel('increase')">
            <img src="/static/volume-down.png" alt="volume" class="control-button"
                onclick="changeVolumeLevel('decrease')">
        </div>
    </div>
    <br>
</body>

</html>
