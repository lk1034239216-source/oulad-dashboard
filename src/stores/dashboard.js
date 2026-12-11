import { defineStore } from 'pinia'

// 全组共用的大屏状态：课程/周次/学生/象限四个全局选中项 + JSON 读取工具
export const useDashboardStore = defineStore('dashboard', {
  state: () => ({
    // 默认演示班次，成员 A 的 courses.json 出来后由顶部下拉框切换
    selectedCourse: 'FFF_2014J',
    // 当前教学周，规范默认期中督学窗口第 16 周
    currentWeek: 16,
    // 成员 D 的雷达图依赖这个 id 下钻
    selectedStudentId: null,
    // 成员 C 的散点图象限筛选：null=全部，可选 'Q1_标杆' 等
    selectedQuadrant: null,
    // 成员 A 的班次列表与周度趋势数据
    courses: [],
    coursesLoaded: false,
    hasUserSwitchedCourse: false,
    overviewTrend: null,
    overviewLoading: false,
    overviewError: null,
    // 简单的内存缓存，避免同一份 JSON 反复请求
    cache: {},
    loading: false,
    error: null
  }),

  getters: {
    hasSelection: (state) => state.selectedStudentId !== null,

    courseOptions: (state) => {
      if (state.courses.length) {
        return state.courses.map((item) => {
          const courseKey = item.course_key || item.code || state.selectedCourse
          const displayName = item.display_name || item.label || courseKey
          return {
            ...item,
            course_key: courseKey,
            display_name: displayName,
            total_students: Number(item.total_students ?? 0),
            min_week: Number(item.min_week ?? -2),
            max_week: Number(item.max_week ?? 35),
            default_week: Number(item.default_week ?? 16),
            // 兼容旧字段读取
            code: courseKey,
            label: displayName
          }
        })
      }
      return [
        {
          course_key: state.selectedCourse,
          display_name: state.selectedCourse,
          total_students: 0,
          min_week: -2,
          max_week: 35,
          default_week: 16,
          code: state.selectedCourse,
          label: state.selectedCourse
        }
      ]
    },

    currentCourseMeta() {
      return (
        this.courseOptions.find((c) => c.course_key === this.selectedCourse) || {
          course_key: this.selectedCourse,
          display_name: this.selectedCourse,
          total_students: 0,
          min_week: -2,
          max_week: 35,
          default_week: 16
        }
      )
    },

    currentWeekStats: (state) => {
      const series = state.overviewTrend?.weekly_series
      if (!Array.isArray(series) || !series.length) return null
      return series.find((item) => Number(item.week) === Number(state.currentWeek)) || null
    },

    prevWeekStats: (state) => {
      const series = state.overviewTrend?.weekly_series
      if (!Array.isArray(series) || !series.length) return null
      return series.find((item) => Number(item.week) === Number(state.currentWeek) - 1) || null
    }
  },

  actions: {
    async loadCourses() {
      try {
        const data = await this.fetchJson('courses.json')
        const rawList = Array.isArray(data)
          ? data
          : Array.isArray(data?.courses)
            ? data.courses
            : []
        this.courses = rawList
        this.coursesLoaded = true

        if (!this.hasUserSwitchedCourse && data && !Array.isArray(data) && data.default_course) {
          const exists = rawList.some((c) => (c.course_key || c.code) === data.default_course)
          if (exists) {
            this.selectedCourse = data.default_course
          }
        }

        const meta = this.currentCourseMeta
        if (meta && Number.isFinite(meta.default_week)) {
          this.currentWeek = meta.default_week
        }
      } catch {
        // courses.json 不可用时保留默认班次兜底
      }
    },

    async loadOverviewTrend(options) {
      const targetCourse = this.selectedCourse
      this.overviewLoading = true
      this.overviewError = null
      try {
        const data = await this.fetchCourseJson('overview_trend', options)
        if (this.selectedCourse !== targetCourse) return
        this.overviewTrend = data
      } catch (err) {
        if (this.selectedCourse !== targetCourse) return
        this.overviewTrend = null
        this.overviewError = err?.message || '加载趋势数据失败'
      } finally {
        if (this.selectedCourse === targetCourse) {
          this.overviewLoading = false
        }
      }
    },

    setCourse(code) {
      if (!code || code === this.selectedCourse) return
      this.hasUserSwitchedCourse = true
      this.selectedCourse = code
      this.selectedStudentId = null
      this.selectedQuadrant = null
      this.overviewTrend = null
      this.overviewError = null
      this.cache = {}
      const meta = this.courseOptions.find((c) => c.course_key === code)
      this.currentWeek = Number.isFinite(meta?.default_week) ? meta.default_week : 16
    },

    setWeek(week) {
      const meta = this.currentCourseMeta
      const minW = Number.isFinite(meta?.min_week) ? meta.min_week : -2
      const maxW = Number.isFinite(meta?.max_week) ? meta.max_week : 35
      const n = Math.round(Number(week))
      if (!Number.isFinite(n)) return
      this.currentWeek = Math.min(Math.max(n, minW), maxW)
    },

    selectStudent(id) {
      if (id === null || id === undefined || id === '') {
        this.selectedStudentId = null
        return
      }
      this.selectedStudentId = id === this.selectedStudentId ? null : String(id)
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