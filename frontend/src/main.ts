import {label} from "./status.js"

async function check() {
  const api = document.querySelector("#api")!
  const model = document.querySelector("#model")!
  api.textContent = model.textContent = "检查中…"
  try {
    const res = await fetch("/api/health", {cache: "no-store"})
    if (!res.ok) throw Error()
    const state = await res.json()
    api.textContent = label(state.api)
    model.textContent = state.model + " · " + label(state.ollama)
  } catch {
    api.textContent = "无法连接"
    model.textContent = "未检查"
  }
}
document.querySelector("button")!.addEventListener("click", check)
void check()
