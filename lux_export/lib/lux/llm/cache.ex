defmodule Lux.LLM.Cache do
  @moduledoc """
  Deterministic SHA-256 prompt response caching to eliminate redundant upstream inference.
  """
  
  def normalize_prompt(prompt) do
    prompt
    |> String.downcase()
    |> String.split()
    |> Enum.join(" ")
  end

  def compute_key(prompt, strategy \\ :default) do
    normalized = normalize_prompt(prompt)
    :crypto.hash(:sha256, "#{normalized}|#{strategy}") |> Base.encode16(case: :lower)
  end
end
