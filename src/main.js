import { createApp } from 'vue'
import { createPinia } from 'pinia'
import * as echarts from 'echarts'
import App from './App.vue'
import theme from './assets/echarts-theme.json'
import './styles/variables.css'
import './styles/global.css'

echarts.registerTheme('oulad-dark', theme)

createApp(App).use(createPinia()).mount('#app')