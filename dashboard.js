(() => {
  const d = window.DASH || {};
  const riskLabels = d.risk_labels || ["Low", "Medium", "High", "Critical"];
  const riskCounts = d.risk_counts || [0, 0, 0, 0];
  const trendLabels = d.trend_labels || [];
  const trendCounts = d.trend_counts || [];

  const riskCtx = document.getElementById("riskChart");
  if (riskCtx) {
    new Chart(riskCtx, {
      type: "doughnut",
      data: {
        labels: riskLabels,
        datasets: [{
          data: riskCounts
        }]
      },
      options: {
        plugins: {
          legend: { position: "bottom" }
        }
      }
    });
  }

  const trendCtx = document.getElementById("trendChart");
  if (trendCtx) {
    new Chart(trendCtx, {
      type: "line",
      data: {
        labels: trendLabels,
        datasets: [{
          label: "Runs",
          data: trendCounts,
          tension: 0.25
        }]
      },
      options: {
        scales: {
          y: { beginAtZero: true }
        },
        plugins: {
          legend: { display: false }
        }
      }
    });
  }
})();