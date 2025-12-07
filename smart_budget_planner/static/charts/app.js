document.addEventListener("DOMContentLoaded", () => {

    // These values come from Flask (Jinja)
    const pieLabels = JSON.parse('{{ pie_labels|tojson|safe }}');
    const pieValues = JSON.parse('{{ pie_values|tojson|safe }}');

    const barLabels = JSON.parse('{{ bar_labels|tojson|safe }}');
    const barValues = JSON.parse('{{ bar_values|tojson|safe }}');

    // PIE CHART
    new Chart(document.getElementById("pieChart"), {
        type: "pie",
        data: {
            labels: pieLabels,
            datasets: [{
                data: pieValues,
                backgroundColor: [
                    "#6a5acd", "#5a4fcf", "#4c3fc6", "#3d30bd",
                    "#2d20b4", "#1f12a8", "#14097f"
                ]
            }]
        }
    });

    // BAR CHART
    new Chart(document.getElementById("barChart"), {
        type: "bar",
        data: {
            labels: barLabels,
            datasets: [{
                label: "Monthly Spending",
                data: barValues,
                backgroundColor: "#6a5acd"
            }]
        },
        options: {
            scales: {
                y: { beginAtZero: true }
            }
        }
    });

});