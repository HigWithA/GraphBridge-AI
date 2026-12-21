import test from "node:test"
import assert from "node:assert/strict"
import {label} from "../dist/status.js"

test("distinguish missing weights from offline service", () => {
  assert.equal(label("ready"), "已就绪")
  assert.equal(label("missing"), "未找到指定模型")
  assert.equal(label("offline"), "无法连接")
  assert.notEqual(label(null), "已就绪")
})
