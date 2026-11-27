document.addEventListener('DOMContentLoaded', function() {
    let weeklyChartInstance = null;
    let exerciseChartInstance = null;

    function getThemeColors() {
        const isDark = document.documentElement.getAttribute('data-theme') === 'dark';
        return {
            textColor: isDark ? '#94A3B8' : '#64748B',
            gridColor: isDark ? 'rgba(255, 255, 255, 0.08)' : 'rgba(0, 0, 0, 0.06)',
            surfaceBg: isDark ? '#131B2E' : '#FFFFFF',
            emerald: '#10B981',
            emeraldHover: '#059669',
            emeraldLight: isDark ? 'rgba(16, 185, 129, 0.25)' : 'rgba(16, 185, 129, 0.18)',
            palette: ['#10B981', '#3B82F6', '#8B5CF6', '#F59E0B', '#EC4899', '#06B6D4']
        };
    }

    // Initialize Default Charts
    function initCharts() {
        const colors = getThemeColors();
        const weeklyCanvas = document.getElementById('weeklyChart');
        const exerciseCanvas = document.getElementById('exerciseChart');

        if (weeklyCanvas) {
            const ctx = weeklyCanvas.getContext('2d');
            const gradient = ctx.createLinearGradient(0, 0, 0, 260);
            gradient.addColorStop(0, 'rgba(16, 185, 129, 0.85)');
            gradient.addColorStop(1, 'rgba(16, 185, 129, 0.15)');

            weeklyChartInstance = new Chart(weeklyCanvas, {
                type: 'bar',
                data: {
                    labels: ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'],
                    datasets: [{
                        label: 'Workouts Completed',
                        data: [0, 0, 0, 0, 0, 0, 0],
                        backgroundColor: gradient,
                        borderColor: colors.emerald,
                        borderWidth: 2,
                        borderRadius: 6,
                        borderSkipped: false
                    }]
                },
                options: {
                    responsive: true,
                    maintainAspectRatio: false,
                    plugins: {
                        legend: { display: false },
                        tooltip: {
                            backgroundColor: colors.surfaceBg,
                            titleColor: colors.textColor,
                            bodyColor: colors.emerald,
                            borderColor: colors.gridColor,
                            borderWidth: 1,
                            padding: 10,
                            displayColors: false
                        }
                    },
                    scales: {
                        y: {
                            beginAtZero: true,
                            ticks: {
                                color: colors.textColor,
                                stepSize: 1,
                                font: { family: 'Plus Jakarta Sans', size: 11 }
                            },
                            grid: { color: colors.gridColor }
                        },
                        x: {
                            ticks: {
                                color: colors.textColor,
                                font: { family: 'Plus Jakarta Sans', size: 11 }
                            },
                            grid: { display: false }
                        }
                    }
                }
            });
        }

        if (exerciseCanvas) {
            exerciseChartInstance = new Chart(exerciseCanvas, {
                type: 'doughnut',
                data: {
                    labels: ['No Activity'],
                    datasets: [{
                        data: [1],
                        backgroundColor: [colors.gridColor],
                        borderWidth: 0
                    }]
                },
                options: {
                    responsive: true,
                    maintainAspectRatio: false,
                    plugins: {
                        legend: {
                            position: 'bottom',
                            labels: {
                                color: colors.textColor,
                                font: { family: 'Plus Jakarta Sans', size: 11 },
                                boxWidth: 12,
                                padding: 12
                            }
                        }
                    },
                    cutout: '72%'
                }
            });
        }
    }

    // Fetch and populate with Server Data
    function updateChartsWithServerData() {
        fetch('/dashboard_data')
            .then(response => response.json())
            .then(data => {
                if (data.success) {
                    const colors = getThemeColors();

                    // 1. Weekly Activity
                    if (data.weekly_activity && weeklyChartInstance) {
                        const labels = data.weekly_activity.labels || [];
                        const values = data.weekly_activity.values || [];
                        
                        weeklyChartInstance.data.labels = labels;
                        weeklyChartInstance.data.datasets[0].data = values;
                        weeklyChartInstance.update();
                    }

                    // 2. Exercise Distribution
                    if (data.exercise_distribution && exerciseChartInstance) {
                        const labels = data.exercise_distribution.labels || [];
                        const values = data.exercise_distribution.values || [];

                        if (values.length > 0 && values.some(v => v > 0)) {
                            exerciseChartInstance.data.labels = labels;
                            exerciseChartInstance.data.datasets[0].data = values;
                            exerciseChartInstance.data.datasets[0].backgroundColor = colors.palette.slice(0, labels.length);
                        } else {
                            exerciseChartInstance.data.labels = ['No logged reps yet'];
                            exerciseChartInstance.data.datasets[0].data = [1];
                            exerciseChartInstance.data.datasets[0].backgroundColor = [colors.gridColor];
                        }
                        exerciseChartInstance.update();
                    }
                }
            })
            .catch(error => {
                console.error('Error fetching dashboard data:', error);
            });
    }

    // Sync charts on Theme Switch
    window.addEventListener('themeChanged', () => {
        const colors = getThemeColors();
        if (weeklyChartInstance) {
            weeklyChartInstance.options.scales.x.ticks.color = colors.textColor;
            weeklyChartInstance.options.scales.y.ticks.color = colors.textColor;
            weeklyChartInstance.options.scales.y.grid.color = colors.gridColor;
            weeklyChartInstance.update();
        }
        if (exerciseChartInstance) {
            exerciseChartInstance.options.plugins.legend.labels.color = colors.textColor;
            exerciseChartInstance.update();
        }
    });

    // Initialize
    initCharts();
    updateChartsWithServerData();

    // Refresh Button Listener
    const refreshBtn = document.getElementById('refresh-stats-btn');
    if (refreshBtn) {
        refreshBtn.addEventListener('click', function() {
            refreshBtn.classList.add('fa-spin');
            updateChartsWithServerData();
            setTimeout(() => {
                refreshBtn.classList.remove('fa-spin');
                if (window.showToast) window.showToast('Analytics refreshed', 'info');
            }, 600);
        });
    }
});
