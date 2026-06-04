import { boot } from 'quasar/wrappers'
import axios from 'axios'

// Configuramos la URL de tu API local de FastAPI
const api = axios.create({ baseURL: 'http://192.168.0.18:8000' })

export default boot(({ app }) => {
  app.config.globalProperties.$axios = axios
  app.config.globalProperties.$api = api
})

export { api }
