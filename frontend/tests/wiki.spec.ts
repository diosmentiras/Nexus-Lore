import { test, expect } from "@playwright/test"
import { execFileSync } from "node:child_process"
import { resolve } from "node:path"
import { pathToFileURL } from "node:url"

test("静态维基可从本地文件浏览、搜索、跳转且不加载远程资源", async ({ page }, info) => {
  const folder = info.outputPath("离线站点")
  execFileSync(
    "python",
    [resolve("../backend/scripts/export_wiki.py"), resolve("public/examples/echo-isles.json"), "--out", folder],
    { encoding: "utf-8" },
  )
  const remote: string[] = []
  const errors: string[] = []
  page.on("request", (request) => {
    if (!request.url().startsWith("file:")) remote.push(request.url())
  })
  page.on("pageerror", (error) => errors.push(error.message))
  page.on("console", (message) => {
    if (message.type() === "error") errors.push(message.text().slice(0, 130))
  })
  await page.goto(pathToFileURL(resolve(folder, "index.html")).href)
  await expect(page.getByRole("heading", { name: "回声群岛" })).toBeVisible()
  await expect(page.locator(".cards article")).toHaveCount(5)
  const search = page.getByRole("searchbox")
  await search.fill("查无此人")
  await expect(page.getByText("没有匹配的记录")).toBeVisible()
  await search.fill("林清")
  await expect(page.getByText("没有匹配的记录")).toBeHidden()
  await page.getByRole("link", { name: "林清", exact: true }).click()
  await expect(page.getByRole("heading", { name: "人物小传" })).toBeVisible()
  for (const label of ["时间线", "关系", "来源", "设定索引"]) {
    await page.getByRole("link", { name: label, exact: true }).click()
    const sizes = await page.evaluate(() => [document.documentElement.scrollWidth, window.innerWidth])
    expect(sizes[0]).toBeLessThanOrEqual(sizes[1]!)
  }
  expect(remote).toEqual([])
  expect(errors).toEqual([])
})
