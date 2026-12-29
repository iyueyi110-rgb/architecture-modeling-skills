# frozen_string_literal: true

require 'sketchup'
require 'socket'

module LocalSketchUpMcpAutoStart
  class StartupObserver < Sketchup::AppObserver
    # Only application startup triggers this callback. Opening another SKP
    # must not undo the user's Stop Server command.
    def onExtensionsLoaded
      return if @attempted
      @attempted = true
      return unless defined?(::MCPforSketchUp::Core::Application)
      return unless defined?(::MCPforSketchUp::Core::Config)
      plugin = Sketchup.extensions.find { |ext| ext.name == 'MCP Server for SketchUp' }
      return unless plugin && plugin.loaded?

      app = ::MCPforSketchUp::Core::Application
      config = ::MCPforSketchUp::Core::Config
      return if app.running?
      unless config.host == '127.0.0.1' && config.port == 9876
        warn 'SketchUp MCP Auto Start: expected 127.0.0.1:9876. Check MCP Server settings.'
        return
      end

      # A second SketchUp process must leave the first session alone.
      Socket.open(:INET, :STREAM, 0) do |probe|
        probe.bind(Socket.sockaddr_in(config.port, config.host))
      end
      app.start
    rescue Errno::EADDRINUSE, Errno::EACCES
      warn 'SketchUp MCP Auto Start: port 9876 is busy or unavailable. Skipped.'
    rescue StandardError => error
      warn "SketchUp MCP Auto Start: #{error.class}. Use MCP Server > Start Server."
    end
  end

  unless file_loaded?(__FILE__)
    @observer = StartupObserver.new
    Sketchup.add_observer(@observer)
    file_loaded(__FILE__)
  end
end
