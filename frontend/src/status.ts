export function label(value: unknown): string {
  if (value === "ready") return "已就绪"
  if (value === "missing") return "未找到指定模型"
  return "无法连接"
}
