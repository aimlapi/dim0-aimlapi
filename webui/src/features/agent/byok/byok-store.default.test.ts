import { afterEach, describe, expect, it, vi } from "vitest"


// The store reads localStorage once at module load, so each case re-imports it.
const freshStore = async () => {
  vi.resetModules()
  return (await import("./byok-store")).useByokStore.getState()
}


describe("byok-store — preselected provider", () => {
  afterEach(() => localStorage.clear())

  it("preselects AI/ML API on a device with no saved config", async () => {
    localStorage.clear()
    const s = await freshStore()
    expect(s.provider).toBe("aimlapi")
    expect(s.configured).toBe(false)
  })

  it("keeps a saved provider and key untouched", async () => {
    localStorage.setItem(
      "dim0.byok",
      JSON.stringify({ provider: "openrouter", llm: { openrouter: { apiKey: "sk-or", model: "" } } }),
    )
    const s = await freshStore()
    expect(s.provider).toBe("openrouter")
    expect(s.asConfig()).toEqual({ provider: "openrouter", apiKey: "sk-or", model: "openai/gpt-5.4" })
  })

  it("migrates the legacy single-key shape to OpenRouter as before", async () => {
    localStorage.setItem("dim0.byok", JSON.stringify({ apiKey: "sk-old", model: "" }))
    const s = await freshStore()
    expect(s.provider).toBe("openrouter")
    expect(s.llm.openrouter?.apiKey).toBe("sk-old")
  })
})
