defmodule Lux.LLM.ProviderLayerTest do
  use ExUnit.Case
  alias Lux.LLM.{FallbackChain, CostTracker, Cache}

  defmodule MockOpenAI do
    @behaviour Lux.LLM.Provider
    def call(_model, _prompt, _opts), do: {:error, :rate_limit_429}
  end

  defmodule MockGemini do
    @behaviour Lux.LLM.Provider
    def call(_model, prompt, _opts) do
      {:ok, %{content: "Gemini Success: #{prompt}", tokens: %{prompt: 10, completion: 5}, cost: 0.0001}}
    end
  end

  test "smart failover cascades from OpenAI to Gemini successfully" do
    chain = [{MockOpenAI, "gpt-4o"}, {MockGemini, "gemini-1.5-flash"}]
    assert {:ok, resp} = FallbackChain.call_with_fallback(chain, "Hello Lux", [], [])
    assert resp.content =~ "Gemini Success"
    assert resp.provider_module == MockGemini
  end

  test "cost tracker computes accurate USD spending" do
    cost = CostTracker.calculate_cost(1_000_000, 1_000_000, 2.50, 10.00)
    assert cost == 12.50
  end

  test "cache generates deterministic sha256 hash" do
    k1 = Cache.compute_key("  Hello   Lux! ")
    k2 = Cache.compute_key("hello lux!")
    assert k1 == k2
  end
end
