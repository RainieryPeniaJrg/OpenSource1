/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using System.Diagnostics;
using System.Net.Http.Headers;
using System.Net.Http.Json;
using System.Net;
using System.Net.Sockets;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;

namespace OpenSource1.Parte3Tests.TestInfrastructure;

/// <summary>Private real broker with persistent owned disk, loopback ports and bounded resources.</summary>
public sealed class RabbitLab : IAsyncDisposable
{
    public const string Image = "rabbitmq:4.3.7-management@sha256:8e913a7748f808be4ce117c3df11817935775bcd83934d4de92441a7e93e9899";
    private const string Scope = "messaging-tests";
    private readonly string run = Environment.GetEnvironmentVariable("AXION_RUN_ID") ?? "p3-20261113T001259Z";
    private readonly string name = "axion-p3-broker-" + Guid.NewGuid().ToString("N");
    private string? id;
    private bool volumeCreated;
    public string Password { get; } = Convert.ToHexString(RandomNumberGenerator.GetBytes(24));
    public int Port { get; private set; }
    public HttpClient Management { get; } = new() { Timeout = TimeSpan.FromSeconds(5) };
    private string Volume => name + "-data";

    public async Task StartAsync()
    {
        var scratch = Environment.GetEnvironmentVariable("AXION_SCRATCH") ?? throw new InvalidOperationException("owned_scratch_required");
        var path = Path.Combine(scratch, name + ".env");
        await File.WriteAllTextAsync(path, $"RABBITMQ_DEFAULT_USER=axionlab\nRABBITMQ_DEFAULT_PASS={Password}\nRABBITMQ_DEFAULT_VHOST=axion\nRABBITMQ_SERVER_ADDITIONAL_ERL_ARGS=+S 2:2 +A 4\n");
        if (!OperatingSystem.IsWindows()) File.SetUnixFileMode(path, UnixFileMode.UserRead | UnixFileMode.UserWrite);
        using var amqpReservation = new TcpListener(IPAddress.Loopback, 0);
        using var httpReservation = new TcpListener(IPAddress.Loopback, 0);
        amqpReservation.Start(); httpReservation.Start();
        Port = ((IPEndPoint)amqpReservation.LocalEndpoint).Port;
        var httpPort = ((IPEndPoint)httpReservation.LocalEndpoint).Port;
        amqpReservation.Stop(); httpReservation.Stop();
        await Docker("volume", "create", "--label", $"axion-parte3.run={run}", "--label", $"axion-parte3.scope={Scope}", Volume);
        volumeCreated = true;
        id = (await Docker("run", "-d", "--name", name, "--hostname", name,
            "--label", $"axion-parte3.run={run}", "--label", $"axion-parte3.scope={Scope}",
            "--memory", "512m", "--memory-swap", "768m", "--cpus", "1", "--pids-limit", "256",
            "--env-file", path, "--mount", $"type=volume,src={Volume},dst=/var/lib/rabbitmq",
            "-p", $"127.0.0.1:{Port}:5672", "-p", $"127.0.0.1:{httpPort}:15672", Image)).Trim();
        Management.BaseAddress = new Uri($"http://127.0.0.1:{httpPort}/api/");
        Management.DefaultRequestHeaders.Authorization = new AuthenticationHeaderValue("Basic", Convert.ToBase64String(Encoding.UTF8.GetBytes("axionlab:" + Password)));
        await ReadyAsync();
    }

    public async Task ReadyAsync()
    {
        using var timeout = new CancellationTokenSource(TimeSpan.FromSeconds(90));
        while (!timeout.IsCancellationRequested)
        {
            try { if ((await Management.GetAsync("health/checks/ready-to-serve-clients", timeout.Token)).IsSuccessStatusCode) return; }
            catch (HttpRequestException) { }
            await Task.Delay(300, timeout.Token);
        }
        throw new TimeoutException("owned_broker_not_ready");
    }

    public async Task StopAsync() { await OwnContainer(); await Docker("stop", "-t", "5", id!); }
    public async Task PauseAsync(bool pause) { await OwnContainer(); await Docker(pause ? "pause" : "unpause", id!); }
    public async Task RestartAsync() { await OwnContainer(); await Docker("start", id!); await ReadyAsync(); }
    public async Task<JsonElement> GetMessage(string queue, bool requeue = false)
    {
        var response = await Management.PostAsJsonAsync($"queues/axion/{Uri.EscapeDataString(queue)}/get",
            new { count = 1, ackmode = requeue ? "ack_requeue_true" : "ack_requeue_false", encoding = "auto", truncate = 65536 });
        response.EnsureSuccessStatusCode();
        return (await response.Content.ReadFromJsonAsync<JsonElement>()).Clone();
    }

    private async Task OwnContainer()
    {
        if (id is null) throw new InvalidOperationException("missing_owned_broker");
        var labels = JsonSerializer.Deserialize<Dictionary<string, string>>(await Docker("inspect", "--format", "{{json .Config.Labels}}", id))!;
        if (labels.GetValueOrDefault("axion-parte3.run") != run || labels.GetValueOrDefault("axion-parte3.scope") != Scope)
            throw new InvalidOperationException("broker_ownership_mismatch");
    }

    public async ValueTask DisposeAsync()
    {
        Management.Dispose();
        if (id is not null) { await OwnContainer(); await Docker("rm", "-f", id); }
        if (volumeCreated)
        {
            var labels = JsonSerializer.Deserialize<Dictionary<string, string>>(await Docker("volume", "inspect", "--format", "{{json .Labels}}", Volume))!;
            if (labels.GetValueOrDefault("axion-parte3.run") != run || labels.GetValueOrDefault("axion-parte3.scope") != Scope)
                throw new InvalidOperationException("broker_volume_ownership_mismatch");
            await Docker("volume", "rm", Volume);
        }
    }

    public static async Task<string> Docker(params string[] args)
    {
        var info = new ProcessStartInfo("docker") { RedirectStandardOutput = true, RedirectStandardError = true, UseShellExecute = false };
        foreach (var arg in args) info.ArgumentList.Add(arg);
        using var process = Process.Start(info)!;
        var output = process.StandardOutput.ReadToEndAsync();
        var error = process.StandardError.ReadToEndAsync();
        await process.WaitForExitAsync(); await error;
        if (process.ExitCode != 0) throw new InvalidOperationException($"owned_broker_operation_failed_{process.ExitCode}");
        return await output;
    }
}
