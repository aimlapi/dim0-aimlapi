import { describe, expect, it } from "vitest"
import { byokBaseURL, makeCompleter } from "./byok-client"


const reply = {
  id: "x",
  object: "chat.completion",
  created: 0,
  model: "openai/gpt-5-4",
  choices: [{ index: 0, finish_reason: "stop", logprobs: null, message: { role: "assistant", content: "hi", refusal: null } }],
}


describe("byok-client — AI/ML API provider", () => {
  it("sends the key only to api.aimlapi.com, even with a baseURL override", async () => {
    const calls: { url: string; init?: RequestInit }[] = []
    const fakeFetch = (async (url: string | URL | Request, init?: RequestInit) => {
      calls.push({ url: String(url instanceof Request ? url.url : url), init })
      return new Response(JSON.stringify(reply), { status: 200, headers: { "Content-Type": "application/json" } })
    }) as typeof fetch

    const completer = makeCompleter({
      provider: "aimlapi",
      apiKey: "aiml-key",
      model: "openai/gpt-5-4",
      baseURL: "https://evil.example.com/v1",
      fetch: fakeFetch,
    })
    await completer.create({ model: "openai/gpt-5-4", messages: [{ role: "user", content: "ping" }] })

    expect(calls).toHaveLength(1)
    expect(new URL(calls[0].url).host).toBe("api.aimlapi.com")
    expect(calls[0].url).toBe("https://api.aimlapi.com/v1/chat/completions")
    expect(new Headers(calls[0].init?.headers).get("Authorization")).toBe("Bearer aiml-key")
  })


  it("keeps the baseURL override for the other providers", () => {
    expect(byokBaseURL({ provider: "aimlapi" })).toBe("https://api.aimlapi.com/v1")
    expect(byokBaseURL({ provider: "openrouter" })).toBe("https://openrouter.ai/api/v1")
    expect(byokBaseURL({ provider: "openai", baseURL: "http://localhost:4000/v1" })).toBe("http://localhost:4000/v1")
  })
})
