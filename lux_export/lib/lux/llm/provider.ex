defmodule Lux.LLM.Provider do
  @moduledoc """
  Universal LLM Provider Behaviour defining the standard contract for all upstream services
  (OpenAI, Anthropic, Gemini, Ollama, etc.) in Lux.
  """
  
  @type t :: %__MODULE__{
    name: atom(),
    cost_per_1m_input: float(),
    cost_per_1m_output: float(),
    capabilities: MapSet.t(atom()),
    healthy: boolean()
  }

  defstruct [:name, :cost_per_1m_input, :cost_per_1m_output, capabilities: MapSet.new(), healthy: true]

  @callback call(model :: String.t(), prompt :: String.t(), opts :: keyword()) :: 
    {:ok, map()} | {:error, term()}
  
  @callback health_check(model :: String.t()) :: :ok | {:error, term()}
  
  @optional_callbacks health_check: 1
end
