/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using System.Diagnostics;
using System.Security.Cryptography;
using Npgsql;

namespace OpenSource1.Parte3Tests.TestInfrastructure;

[CollectionDefinition(Name, DisableParallelization = true)]
public sealed class Parte3Collection : ICollectionFixture<Parte3Fixture>
{
    public const string Name = "Parte3Serial";
}

/// <summary>Exclusive, bounded PostgreSQL lab. No named volume or foreign resource is removed.</summary>
public sealed class Parte3Fixture : IAsyncLifetime
{
    private readonly string run = Environment.GetEnvironmentVariable("AXION_RUN_ID") ?? "p3-20261113T001259Z";
    private readonly string instance = $"axion-parte3-tests-{Guid.NewGuid():N}";
    private string? containerId;
    private string password = "";
    private int port;
    public string AppConnectionString => Connection("AxionERP_App");
    public string IdentityConnectionString => Connection("AxionERP_Identity");
    public string AdminConnectionString => Connection("postgres");

    public string Connection(string database) => new NpgsqlConnectionStringBuilder
    {
        Host = "127.0.0.1", Port = port, Database = database, Username = "postgres",
        Password = password, Timeout = 3, CommandTimeout = 15, IncludeErrorDetail = false
    }.ConnectionString;

    public async Task InitializeAsync()
    {
        var scratch = Environment.GetEnvironmentVariable("AXION_SCRATCH")
            ?? throw new InvalidOperationException("AXION_SCRATCH must name the authorized private lab directory.");
        password = Convert.ToHexString(RandomNumberGenerator.GetBytes(24));
        var secret = Path.Combine(scratch, instance + ".env");
        using (var stream = new FileStream(secret, FileMode.CreateNew, FileAccess.Write, FileShare.None,
                   4096, FileOptions.None))
        {
            if (!OperatingSystem.IsWindows()) File.SetUnixFileMode(secret, UnixFileMode.UserRead | UnixFileMode.UserWrite);
            using var writer = new StreamWriter(stream);
            await writer.WriteLineAsync("POSTGRES_PASSWORD=" + password);
        }
        containerId = (await Docker("run", "-d", "--name", instance, "--label", "axion-parte3=true",
            "--label", $"axion-parte3.run={run}", "--memory", "512m", "--memory-swap", "768m",
            "--label", "axion-parte3.scope=postgres-tests",
            "--cpus", "1", "--pids-limit", "128", "--env-file", secret,
            "--tmpfs", "/var/lib/postgresql/data:rw,size=384m",
            "-p", "127.0.0.1::5432", "postgres:17-alpine")).Trim();
        var binding = (await Docker("port", containerId, "5432/tcp")).Trim();
        port = int.Parse(binding.Split(':')[^1]);
        using var deadline = new CancellationTokenSource(TimeSpan.FromSeconds(60));
        while (true)
        {
            try
            {
                await using var connection = new NpgsqlConnection(AdminConnectionString);
                await connection.OpenAsync(deadline.Token);
                foreach (var database in new[] { "AxionERP_App", "AxionERP_Identity" })
                {
                    await using var command = new NpgsqlCommand($"CREATE DATABASE \"{database}\"", connection);
                    await command.ExecuteNonQueryAsync(deadline.Token);
                }
                break;
            }
            catch (NpgsqlException) when (!deadline.IsCancellationRequested)
            {
                await Task.Delay(250, deadline.Token);
            }
        }
    }

    public async Task DisposeAsync()
    {
        NpgsqlConnection.ClearAllPools();
        if (containerId is null) return;
        var label = (await Docker("inspect", "--format", "{{index .Config.Labels \"axion-parte3.run\"}}", containerId)).Trim();
        if (label != run) throw new InvalidOperationException("Lab ownership changed; refusing cleanup.");
        await Docker("rm", "-f", containerId);
    }

    public async Task<(int ExitCode, string Output)> RunInitScriptAsync(string script)
    {
        if (containerId is null) throw new InvalidOperationException("Owned lab is not initialized.");
        var info = new ProcessStartInfo("docker") { RedirectStandardOutput = true,
            RedirectStandardError = true, RedirectStandardInput = true, UseShellExecute = false };
        foreach (var argument in new[] { "exec", "-i", "-e", "POSTGRES_USER=postgres", containerId, "bash" })
            info.ArgumentList.Add(argument);
        using var process = Process.Start(info) ?? throw new InvalidOperationException("Docker did not start.");
        var output = process.StandardOutput.ReadToEndAsync();
        var errors = process.StandardError.ReadToEndAsync();
        await process.StandardInput.WriteAsync(script);
        process.StandardInput.Close();
        await process.WaitForExitAsync();
        return (process.ExitCode, await output + await errors);
    }

    public async Task SetPausedAsync(bool paused)
    {
        if (containerId is null) throw new InvalidOperationException("Owned lab is not initialized.");
        await Docker(paused ? "pause" : "unpause", containerId);
    }

    private static async Task<string> Docker(params string[] arguments)
    {
        var info = new ProcessStartInfo("docker") { RedirectStandardOutput = true,
            RedirectStandardError = true, UseShellExecute = false };
        foreach (var argument in arguments) info.ArgumentList.Add(argument);
        using var process = Process.Start(info) ?? throw new InvalidOperationException("Docker did not start.");
        var output = process.StandardOutput.ReadToEndAsync();
        var errors = process.StandardError.ReadToEndAsync();
        await process.WaitForExitAsync();
        await errors;
        if (process.ExitCode != 0) throw new InvalidOperationException($"Docker lab operation failed ({process.ExitCode}).");
        return await output;
    }
}
