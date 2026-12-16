import { useT } from '../i18n'
import { useEffect, useRef } from 'react'
import * as echarts from 'echarts/core'
import { BarChart, PieChart, LineChart } from 'echarts/charts'
import { GridComponent, TooltipComponent, LegendComponent } from 'echarts/components'
import { CanvasRenderer } from 'echarts/renderers'

echarts.use([BarChart, PieChart, LineChart, GridComponent, TooltipComponent, LegendComponent, CanvasRenderer])

export const PALETTE = ['#2f5d3a', '#7fa35b', '#4f6d7a', '#c9852b', '#a5452f', '#9aa59c']

const BASE = {
  color: PALETTE,
  textStyle: { color: '#1d2b22' },
  tooltip: { trigger: 'axis', axisPointer: { type: 'shadow' }, backgroundColor: '#1d2b22', borderWidth: 0, textStyle: { color: '#f5f2ea', fontSize: 12 } },
  grid: { left: 8, right: 16, top: 12, bottom: 8, containLabel: true },
  animationDuration: 500,
}

export default function Chart({ option, height = 320, label }: { option: Record<string, unknown>; height?: number; label?: string }) {
  const tr = useT()
  const ref = useRef<HTMLDivElement>(null)
  const key = JSON.stringify(option)
  const optRef = useRef(option)
  optRef.current = option
  useEffect(() => {
    const option = optRef.current
    if (!ref.current) return
    const chart = echarts.init(ref.current, undefined, { renderer: 'canvas' })
    chart.setOption({ ...BASE, textStyle: { ...BASE.textStyle, fontFamily: getComputedStyle(ref.current).fontFamily }, ...option })
    const ro = new ResizeObserver(() => chart.resize())
    ro.observe(ref.current)
    return () => { ro.disconnect(); chart.dispose() }
  }, [key, tr])
  return <div ref={ref} style={{ width: '100%', height }} role="img" aria-label={label ?? tr('chart.chart')} />
}

/** Horizontal bar chart helper (largest at top). */
export function hbarOption(items: { name: string; value: number }[], opts: { color?: string; percent?: boolean } = {}) {
  const rev = [...items].reverse()
  return {
    xAxis: { type: 'value', splitLine: { lineStyle: { color: '#e6e1d4' } }, axisLabel: { color: '#7b867e', formatter: opts.percent ? (v: number) => `${Math.round(v * 100)}%` : undefined } },
    yAxis: { type: 'category', data: rev.map((d) => d.name), axisLine: { lineStyle: { color: '#d9d3c4' } }, axisTick: { show: false }, axisLabel: { color: '#1d2b22', fontSize: 12 } },
    tooltip: { ...BASE.tooltip, valueFormatter: opts.percent ? (v: number) => `${(v * 100).toFixed(1)}%` : (v: number) => v.toLocaleString(document.documentElement.lang) },
    series: [{ type: 'bar', data: rev.map((d) => d.value), itemStyle: { color: opts.color ?? '#2f5d3a', borderRadius: [0, 2, 2, 0] }, barMaxWidth: 16 }],
  }
}
