defmodule Lux.LLM.Registry do
  @moduledoc """
  Dynamic registry and health manager for LLM providers in Lux.
  """
  use GenServer

  def start_link(opts \\ []) do
    GenServer.start_link(__MODULE__, opts, name: __MODULE__)
  end

  @impl true
  def init(_opts) do
    {:ok, %{providers: %{}}}
  end

  def register(name, module, config) do
    GenServer.call(__MODULE__, {:register, name, module, config})
  end

  def lookup(name) do
    GenServer.call(__MODULE__, {:lookup, name})
  end

  @impl true
  def handle_call({:register, name, module, config}, _from, state) do
    new_providers = Map.put(state.providers, name, {module, config})
    {:reply, :ok, %{state | providers: new_providers}}
  end

  @impl true
  def handle_call({:lookup, name}, _from, state) do
    {:reply, Map.get(state.providers, name), state}
  end
end
