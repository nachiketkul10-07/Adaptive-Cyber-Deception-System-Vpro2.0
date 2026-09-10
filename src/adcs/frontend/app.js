async function loadDashboard() {

    try {

        const healthResponse =
            await fetch(
                "http://127.0.0.1:8000/health"
            );

        const health =
            await healthResponse.json();

        console.log(
            "ADCS status:",
            health.status
        );


        const alertResponse =
            await fetch(
                "http://127.0.0.1:8000/alerts"
            );

        const alertData =
            await alertResponse.json();


        document.getElementById(
            "openAlerts"
        ).textContent =
            alertData.count;


        const container =
            document.getElementById(
                "alertsContainer"
            );

        container.innerHTML = "";


        if (alertData.count === 0) {

            container.innerHTML =
                "<p>No active alerts.</p>";

            return;
        }


        for (
            const alert
            of alertData.alerts
        ) {

            const item =
                document.createElement(
                    "p"
                );

            item.textContent =
                alert.alert_type
                + " | "
                + alert.username
                + " | "
                + alert.trace_id;

            container.appendChild(
                item
            );
        }

    } catch (error) {

        console.error(
            "Dashboard error:",
            error
        );

    }

}


loadDashboard();