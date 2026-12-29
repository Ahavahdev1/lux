defmodule Lux.LLM.CostTracker do
  @moduledoc """
  High-precision token accounting and USD cost calculation per request.
  """
  
  def calculate_cost(prompt_tokens, completion_tokens, cost_in_1m, cost_out_1m) do
    c_in = (prompt_tokens / 1_000_000.0) * cost_in_1m
    c_out = (completion_tokens / 1_000_000.0) * cost_out_1m
    Float.round(c_in + c_out, 6)
  end
end
