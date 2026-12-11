import { defineStore } from 'pinia'

// 全组共用的大屏状态：课程/周次/学生/象限四个全局选中项 + JSON 读取工具
export const useDashboardStore = defineStore('dashboard', {
  state: () => ({
    // 默认演示班次，成员 A 的 courses.json 出来后由顶部下拉框切换
    selectedCourse: 'FFF_2014J',
    // 当前教学周，默认停在最后一个有数据的周（-1 表示未初始化）
    currentWeek: -1,
    // 成员 D 的雷达图依赖这个 id 下钻
    selectedStudentId: null,
    // 成员 C 的散点图象限筛选：null=全部，可选 'high_effort_low_score' 等
    selectedQuadrant: null,
    // 成员 A 的班次列表
    courses: [],
    // 简单的内存缓存，避免同一份 JSON 反复请求
    cache: {},
    loading: false,
    error: null
  }),

  getters: {
    hasSelection: (state) => state.selectedStudentId !== null,
    courseOptions: (state) => (state.courses.length ? state.courses : [{ code: state.selectedCourse, label: state.selectedCourse }])
  },

  actions: {
    setCourse(code) {
      if (!code || code === this.selectedCourse) return
      this.selectedCourse = code
      this.selectedStudentId = null
      this.selectedQuadrant = null
      this.cache = {}
    },

    setWeek(week) {
      this.currentWeek = Number(week)
    },

    selectStudent(id) {
      this.selectedStudentId = id === this.selectedStudentId ? null : id
    },

    setQuadrant(quadrant) {
      this.selectedQuadrant = quadrant === this.selectedQuadrant ? null : quadrant
    },

    // 读取 public/data 下的 JSON，path 相对 public/data 目录
    // 例：fetchJson('FFF_2014J/overview_trend.json')
    async fetchJson(path, { force = false } = {}) {
      const url = this.resolveUrl(path)
      if (!force && this.cache[url]) return this.cache[url]

      this.loading = true
      this.error = null
      try {
        const res = await fetch(url, { cache: 'no-cache' })
        if (!res.ok) throw new Error(`加载 ${path} 失败（HTTP ${res.status}）`)
        const data = await res.json()
        this.cache[url] = data
        return data
      } catch (err) {
        this.error = err.message
        throw err
      } finally {
        this.loading = false
      }
    },

    // 按班次拼路径的快捷方式：fetchCourseJson('overview_trend')
    fetchCourseJson(name, options) {
      return this.fetchJson(`${this.selectedCourse}/${name}.json`, options)
    },

    resolveUrl(path) {
      const base = import.meta.env.BASE_URL || '/'
      const clean = String(path).replace(/^\/+/, '')
      return `${base.replace(/\/+$/, '')}/data/${clean}`
    }
  }
})