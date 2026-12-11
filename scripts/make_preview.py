"""
scripts/make_preview.py —— 生成可独立打开的散点图预览页

用途：在成员 B 的 Vue 框架就绪之前，先把 behavior_scatter.json 渲染出来截图/发群。
产物：preview/behavior-scatter-preview.html（数据内联，双击即可打开，无需起服务）

用法：
    python scripts/make_preview.py
    python scripts/make_preview.py --course FFF_2014J
"""

import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA_ROOT = ROOT / "public" / "data"
PREVIEW_DIR = ROOT / "preview"

TEMPLATE = """<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8" />
<title>班级学情四象限 · 成员C 本地预览</title>
<script src="https://cdn.jsdelivr.net/npm/echarts@5.5.1/dist/echarts.min.js"></script>
<style>
  html, body { margin: 0; padding: 0; background: #0B1120; color: #E5E7EB;
    font-family: 'Microsoft YaHei', 'PingFang SC', sans-serif; }
  .wrap { max-width: 1180px; margin: 0 auto; padding: 16px; }
  .head { display: flex; align-items: baseline; gap: 12px; flex-wrap: wrap; margin-bottom: 10px; }
  .title { font-size: 17px; font-weight: 600; }
  .sub { font-size: 12px; color: #8B98AD; }
  select { background: #151E32; color: #E5E7EB; border: 1px solid #2A3A55;
    border-radius: 6px; padding: 5px 10px; font-size: 13px; margin-left: auto; }
  .panel { background: #151E32; border: 1px solid #2A3A55; border-radius: 8px; padding: 10px; }
  #chart { width: 100%; height: 600px; }
  .tip { margin-top: 10px; font-size: 12px; color: #8B98AD; line-height: 1.7; }
  #fail { display: none; padding: 40px; text-align: center; color: #FF4D4F; font-size: 14px; }
</style>
</head>
<body>
<div class="wrap">
  <div class="head">
    <span class="title">班级学情四象限</span>
    <span class="sub" id="sub"></span>
    <select id="weekSel"></select>
  </div>
  <div class="panel">
    <div id="chart"></div>
    <div id="fail">ECharts 未能从 CDN 加载，请检查网络后刷新</div>
  </div>
  <div class="tip">
    圆点颜色 = 风险等级（红 high / 黄 medium / 绿 low），圆点大小 = 作业逾期缺交率，虚线 = 当周点击中位数与班级均分。
    X 轴按 99 分位截断长尾。点击任意圆点 = 模拟右栏名单点击该生。
  </div>
</div>
<script>
const DATA = __DATA__;
const Q_COLOR = __QCOLOR__;
const C = __SEMANTIC__;

if (typeof echarts === 'undefined') {
  document.getElementById('chart').style.display = 'none';
  document.getElementById('fail').style.display = 'block';
} else {
  const RISK_COLOR = { high: C.high, medium: C.medium, low: C.low };
  const weeks = Object.keys(DATA.snapshots).map(Number).sort((a, b) => a - b);
  const chart = echarts.init(document.getElementById('chart'), null, { renderer: 'canvas' });
  let currentIdx = -1;

  function quantile(arr, q) {
    const s = [...arr].sort((a, b) => a - b);
    const pos = (s.length - 1) * q, base = Math.floor(pos), rest = pos - base;
    return s[base + 1] !== undefined ? s[base] + rest * (s[base + 1] - s[base]) : s[base];
  }

  function area(name, from, to, pos, color) {
    return [
      { name, coord: from, itemStyle: { color, opacity: 0.04 },
        label: { show: true, position: pos, color, fontSize: 12, opacity: 0.85 } },
      { coord: to }
    ];
  }

  function buildOption(snap) {
    const rows = snap.students;
    const p99 = Math.ceil(quantile(rows.map(r => r.clicks), 0.99));
    const median = snap.ref_lines.median_clicks;
    const avgScore = snap.ref_lines.avg_score;
    const axisMax = Math.max(p99, median * 1.2, 100);
    const points = rows.map(r => ({
      id: r.id,
      value: [r.clicks, r.score],
      symbolSize: 6 + Math.min(Math.max(r.late_rate, 0), 1) * 16,
      itemStyle: { color: RISK_COLOR[r.risk_level] || C.textMuted, opacity: 0.82,
        borderColor: 'rgba(255,255,255,.22)', borderWidth: 0.5 },
      quadrant: r.quadrant, lateRate: r.late_rate, riskLevel: r.risk_level
    }));
    return {
      backgroundColor: 'transparent',
      animationDuration: 320,
      grid: { left: 56, right: 28, top: 44, bottom: 44, containLabel: true },
      tooltip: {
        trigger: 'item',
        backgroundColor: '#151E32', borderColor: '#2A3A55', borderWidth: 1,
        padding: [10, 12], textStyle: { color: C.textPrimary, fontSize: 12, lineHeight: 20 },
        extraCssText: 'border-radius:8px;box-shadow:0 6px 20px rgba(0,0,0,.45);',
        formatter: p => {
          const d = p.data; if (!d || !d.id) return '';
          const dot = c => '<span style="display:inline-block;width:7px;height:7px;border-radius:50%;background:' + c + ';margin-right:6px"></span>';
          return '<div style="font-weight:600;margin-bottom:4px">学生 ' + d.id + '</div>'
            + '<div>累计点击：' + d.value[0] + ' 次</div>'
            + '<div>加权均分：' + d.value[1].toFixed(1) + ' 分</div>'
            + '<div>逾期缺交率：' + (d.lateRate * 100).toFixed(0) + '%</div>'
            + '<div style="margin-top:4px">' + dot(RISK_COLOR[d.riskLevel] || C.textMuted) + d.quadrant + ' · ' + d.riskLevel + '</div>';
        }
      },
      toolbox: { right: 16, top: 8, iconStyle: { borderColor: C.textMuted },
        feature: { dataZoom: { yAxisIndex: 'none' }, restore: {} } },
      xAxis: { type: 'value', name: '累计点击量', min: 0, max: axisMax,
        nameTextStyle: { color: C.textMuted, fontSize: 12 },
        axisLine: { show: false }, axisLabel: { color: C.textMuted },
        splitLine: { lineStyle: { color: C.gridLine, type: 'dashed' } } },
      yAxis: { type: 'value', name: '测评均分', min: 0, max: 100,
        nameTextStyle: { color: C.textMuted, fontSize: 12 },
        axisLine: { show: false }, axisLabel: { color: C.textMuted },
        splitLine: { lineStyle: { color: C.gridLine, type: 'dashed' } } },
      dataZoom: [{ type: 'inside', xAxisIndex: 0, filterMode: 'none' }],
      series: [
        { name: '全班学生', type: 'scatter', data: points,
          large: points.length > 1500, largeThreshold: 1500, progressive: 800,
          emphasis: { focus: 'self', itemStyle: { borderColor: '#fff', borderWidth: 1.5 } },
          markLine: { silent: true, symbol: 'none', label: { show: false },
            lineStyle: { color: C.avg, type: 'dashed', width: 1 },
            data: [{ xAxis: median }, { yAxis: avgScore }] },
          markArea: { silent: true, data: [
            area('Q1 标杆', [median, avgScore], [axisMax, 100], 'insideTopRight', Q_COLOR['Q1_标杆']),
            area('Q2 高潜', [0, avgScore], [median, 100], 'insideTopLeft', Q_COLOR['Q2_高潜']),
            area('Q3 高危', [0, 0], [median, avgScore], 'insideBottomLeft', Q_COLOR['Q3_高危']),
            area('Q4 低效', [median, 0], [axisMax, avgScore], 'insideBottomRight', Q_COLOR['Q4_低效'])
          ] } },
        { name: '选中学生', type: 'effectScatter', zlevel: 2,
          rippleEffect: { scale: 3.2, brushType: 'stroke' }, symbolSize: 12,
          itemStyle: { color: '#fff', shadowBlur: 12, shadowColor: 'rgba(255,255,255,.65)' },
          data: [] }
      ]
    };
  }

  function show(week) {
    const snap = DATA.snapshots[String(week)];
    if (!snap) return;
    document.getElementById('sub').textContent =
      '第 ' + week + ' 周快照 · 在读 ' + snap.students.length + ' 人 · 中位点击 '
      + snap.ref_lines.median_clicks + ' · 均分 ' + snap.ref_lines.avg_score;
    chart.setOption(buildOption(snap), true);
    currentIdx = -1;
  }

  const sel = document.getElementById('weekSel');
  weeks.forEach(w => {
    const o = document.createElement('option');
    o.value = w; o.textContent = '第 ' + w + ' 周';
    sel.appendChild(o);
  });
  sel.value = weeks[Math.min(weeks.length - 1, Math.floor(weeks.length * 0.45))];
  sel.onchange = () => show(Number(sel.value));

  chart.on('click', p => {
    const d = p.data; if (!d || !d.id) return;
    chart.setOption({ series: [{}, { data: [{ id: d.id, value: d.value }] }] });
    chart.dispatchAction({ type: 'showTip', seriesIndex: 0, dataIndex: p.dataIndex });
  });

  window.addEventListener('resize', () => chart.resize());
  show(Number(sel.value));
}
</script>
</body>
</html>
"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--course", default="FFF_2014J")
    args = ap.parse_args()

    data_path = DATA_ROOT / args.course / "behavior_scatter.json"
    theme_path = ROOT / "src" / "assets" / "echarts-theme.json"
    payload = json.loads(data_path.read_text(encoding="utf-8"))
    theme = json.loads(theme_path.read_text(encoding="utf-8"))

    html = (
        TEMPLATE.replace("__DATA__", json.dumps(payload, ensure_ascii=False, separators=(",", ":")))
        .replace("__QCOLOR__", json.dumps(theme["quadrantColors"], ensure_ascii=False))
        .replace("__SEMANTIC__", json.dumps(theme["semanticColors"], ensure_ascii=False))
    )

    PREVIEW_DIR.mkdir(parents=True, exist_ok=True)
    out = PREVIEW_DIR / "behavior-scatter-preview.html"
    out.write_text(html, encoding="utf-8")
    print("[out] %s (%.2f MB)" % (out.relative_to(ROOT), len(html.encode("utf-8")) / 1024 / 1024))
    print("[out] 周快照 %d 个: %s" % (len(payload["snapshots"]), ",".join(map(str, payload["meta"]["weeks"]))))


if __name__ == "__main__":
    main()