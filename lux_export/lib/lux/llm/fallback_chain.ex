defmodule Lux.LLM.FallbackChain do
  @moduledoc """
  Resilient cascading execution router that automatically fails over on rate limits (429),
  timeouts, or upstream provider degradation.
  """
  require Logger

  def call_with_fallback([], _prompt, _opts, errors) do
    {:error, {:all_providers_failed, Enum.reverse(errors)}}
  end

  def call_with_fallback([{provider_mod, model} | rest], prompt, opts, errors) do
    case provider_mod.call(model, prompt, opts) do
      {:ok, response} ->
        {:ok, Map.put(response, :provider_module, provider_mod)}
      
      {:error, reason} = err ->
        Logger.warning("[Lux.LLM.FallbackChain] Provider #{inspect(provider_mod)} failed: #{inspect(reason)}. Cascading...")
        call_with_fallback(rest, prompt, opts, [{provider_mod, reason} | errors])
    end
  end
end
