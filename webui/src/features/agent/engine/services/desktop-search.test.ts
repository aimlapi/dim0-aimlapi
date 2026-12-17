import { describe, expect, it } from "vitest"
import { desktopAimlapiSearch, desktopExaSearch, desktopLinkupSearch, desktopSearchPost } from "./desktop-search"


describe("desktopLinkupSearch", () => {
  it("posts to Linkup with the BYOK key and maps results to the /ai/search shape", async () => {
    const calls: { url: string; init?: RequestInit }[] = []
    const fakeFetch = (async (url: string | URL | Request, init?: RequestInit) => {
      calls.push({ url: url as string, init })
      return new Response(
        JSON.stringify({
          results: [
            { url: "https://a.com", name: "A", content: "alpha" },
            { url: "https://b.com" },
          ],
        }),
        { status: 200, headers: { "Content-Type": "application/json" } },
      )
    }) as typeof fetch

    const res = await desktopLinkupSearch("sk-linkup", fakeFetch)({ query: "hello" })

    expect(res.results).toEqual([
      { url: "https://a.com", title: "A", content: "alpha" },
      { url: "https://b.com", title: "", content: "" },
    ])
    expect(calls[0].url).toBe("https://api.linkup.so/v1/search")
    expect(new Headers(calls[0].init?.headers).get("Authorization")).toBe("Bearer sk-linkup")
    expect(JSON.parse(calls[0].init?.body as string)).toMatchObject({
      q: "hello",
      outputType: "searchResults",
    })
  })


  it("throws with the provider status on a non-2xx reply", async () => {
    const fakeFetch = (async () => new Response("nope", { status: 401 })) as typeof fetch
    await expect(desktopLinkupSearch("bad", fakeFetch)({ query: "x" })).rejects.toThrow(/401/)
  })
})


describe("desktopExaSearch", () => {
  it("uses the x-api-key header and maps text/summary to content", async () => {
    const calls: { url: string; init?: RequestInit }[] = []
    const fakeFetch = (async (url: string | URL | Request, init?: RequestInit) => {
      calls.push({ url: url as string, init })
      return new Response(
        JSON.stringify({ results: [{ url: "https://a.com", title: "A", text: "alpha" }] }),
        { status: 200, headers: { "Content-Type": "application/json" } },
      )
    }) as typeof fetch

    const res = await desktopExaSearch("exa-key", fakeFetch)({ query: "q" })

    expect(res.results).toEqual([{ url: "https://a.com", title: "A", content: "alpha" }])
    expect(calls[0].url).toBe("https://api.exa.ai/search")
    expect(new Headers(calls[0].init?.headers).get("x-api-key")).toBe("exa-key")
  })
})


describe("desktopSearchPost", () => {
  it("returns a client for every ported engine, null for unported/undefined", () => {
    for (const engine of ["linkup", "tavily", "perplexity", "exa"]) {
      expect(desktopSearchPost(engine, "k")).toBeTypeOf("function")
    }
    expect(desktopSearchPost("bing", "k")).toBeNull()
    expect(desktopSearchPost(undefined, "k")).toBeNull()
  })
})


describe("desktopAimlapiSearch", () => {
  it("runs the Toolbox web_search tool on tools.aimlapi.com with the BYOK key", async () => {
    const calls: { url: string; init?: RequestInit }[] = []
    const fakeFetch = (async (url: string | URL | Request, init?: RequestInit) => {
      calls.push({ url: url as string, init })
      return new Response(
        JSON.stringify({
          status: "completed",
          output: { results: [{ url: "https://a.com", title: "A", snippet: "alpha" }, { url: "https://b.com" }] },
        }),
        { status: 200, headers: { "Content-Type": "application/json" } },
      )
    }) as typeof fetch

    const res = await desktopAimlapiSearch("aiml-key", fakeFetch)({ query: "hello" })

    expect(res.results).toEqual([
      { url: "https://a.com", title: "A", content: "alpha" },
      { url: "https://b.com", title: "", content: "" },
    ])
    expect(new URL(calls[0].url).host).toBe("tools.aimlapi.com")
    expect(calls[0].url).toBe("https://tools.aimlapi.com/v1/tools/run")
    expect(new Headers(calls[0].init?.headers).get("Authorization")).toBe("Bearer aiml-key")
    // A redirect elsewhere must fail rather than replay the key on another host.
    expect(calls[0].init?.redirect).toBe("error")
    expect(JSON.parse(calls[0].init?.body as string)).toEqual({
      tool: "web_search",
      input: { query: "hello", max_results: 10 },
    })
  })


  it("is registered as a desktop-direct engine", () => {
    expect(desktopSearchPost("aimlapi", "k")).not.toBeNull()
  })
})
