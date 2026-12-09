(() => {
  const dataElement = document.querySelector("#chart-data");
  if (!dataElement) return;

  const data = JSON.parse(dataElement.textContent);
  if (!window.echarts) {
    document.querySelectorAll(".chart-empty").forEach((element) => {
      element.hidden = false;
      element.textContent = "图表库加载失败，请检查网络后刷新页面。";
    });
    return;
  }

  const palette = {
    ink: "#24352f",
    muted: "#8b9690",
    grid: "#edf0eb",
    green: "#5da989",
    mint: "#b9dfcf",
    coral: "#e59079",
    blue: "#86a8cb",
    gold: "#e3be72",
    lilac: "#b2a0cf",
    teal: "#70b8b5",
    rose: "#d78da0",
  };

  function createChart(elementId, emptyId, hasData, configure) {
    const element = document.getElementById(elementId);
    const empty = document.getElementById(emptyId);
    if (!hasData) {
      element.hidden = true;
      empty.hidden = false;
      return null;
    }
    const chart = echarts.init(element);
    chart.setOption(configure());
    window.addEventListener("resize", () => chart.resize());
    return chart;
  }

  createChart("expense-chart", "expense-empty", data.pie.length > 0, () => ({
    color: [palette.green, palette.coral, palette.blue, palette.gold, palette.lilac, palette.teal, palette.rose],
    tooltip: { trigger: "item", formatter: "{b}<br>{c} 元 · {d}%" },
    legend: {
      bottom: 2,
      left: "center",
      itemWidth: 8,
      itemHeight: 8,
      icon: "circle",
      textStyle: { color: palette.muted, fontSize: 11 },
    },
    series: [{
      type: "pie",
      radius: ["54%", "76%"],
      center: ["50%", "43%"],
      avoidLabelOverlap: true,
      itemStyle: { borderColor: "#fff", borderWidth: 4, borderRadius: 7 },
      label: { show: false },
      emphasis: { label: { show: true, fontSize: 13, fontWeight: 600, color: palette.ink } },
      data: data.pie,
    }],
  }));

  createChart("monthly-chart", "monthly-empty", data.hasMonthly, () => ({
    color: [palette.green, palette.coral],
    grid: { left: 48, right: 18, top: 24, bottom: 32 },
    tooltip: { trigger: "axis", axisPointer: { type: "shadow" } },
    legend: { top: 0, right: 8, itemWidth: 9, itemHeight: 9, icon: "circle", textStyle: { color: palette.muted, fontSize: 11 } },
    xAxis: { type: "category", data: data.months, axisTick: { show: false }, axisLine: { lineStyle: { color: palette.grid } }, axisLabel: { color: palette.muted, fontSize: 10 } },
    yAxis: { type: "value", splitLine: { lineStyle: { color: palette.grid, type: "dashed" } }, axisLabel: { color: palette.muted, fontSize: 10 } },
    series: [
      { name: "收入", type: "bar", data: data.income, barMaxWidth: 17, itemStyle: { borderRadius: [5, 5, 0, 0] } },
      { name: "支出", type: "bar", data: data.expense, barMaxWidth: 17, itemStyle: { borderRadius: [5, 5, 0, 0] } },
    ],
  }));

  createChart("daily-chart", "daily-empty", data.hasDaily, () => ({
    color: [palette.green],
    grid: { left: 48, right: 18, top: 20, bottom: 32 },
    tooltip: { trigger: "axis", formatter: (items) => `${items[0].axisValue} 日<br>${items[0].data} 元` },
    xAxis: { type: "category", boundaryGap: false, data: data.days, axisTick: { show: false }, axisLine: { lineStyle: { color: palette.grid } }, axisLabel: { color: palette.muted, fontSize: 10, interval: 4 } },
    yAxis: { type: "value", splitLine: { lineStyle: { color: palette.grid, type: "dashed" } }, axisLabel: { color: palette.muted, fontSize: 10 } },
    series: [{ type: "line", data: data.daily, smooth: 0.35, symbol: "circle", symbolSize: 5, lineStyle: { width: 3 }, itemStyle: { borderWidth: 2, borderColor: "#fff" }, areaStyle: { opacity: 0.1 } }],
  }));
})();
