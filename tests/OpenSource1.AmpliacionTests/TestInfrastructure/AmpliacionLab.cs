/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using System.Diagnostics;
using System.Security.Cryptography;
using System.Text.Json;
using Dapper;
using Microsoft.EntityFrameworkCore;
using Npgsql;
using OpenSource1.Infrastructure.Data;
using OpenSource1.Infrastructure.Identity;

namespace OpenSource1.AmpliacionTests.TestInfrastructure;

/// <summary>Only random databases on this fixture's labelled, bounded container.</summary>
public sealed class AmpliacionLab : IAsyncLifetime
{
    private string? container;
    private string password = "";
    private int port;
    private readonly string name = "axion-ampliacion-t1-" + Guid.NewGuid().ToString("N");
    public string Scratch { get; private set; } = "";
    private string run = "";
    public string Connection(string db) => new NpgsqlConnectionStringBuilder
    {
        Host = "127.0.0.1", Port = port, Database = db, Username = "postgres", Password = password,
        Timeout = 3, CommandTimeout = 15, IncludeErrorDetail = false, Pooling = false
    }.ConnectionString;

    public async Task InitializeAsync()
    {
        if (OperatingSystem.IsWindows()) throw new PlatformNotSupportedException("Private Unix lab required.");
        Scratch = Environment.GetEnvironmentVariable("AXION_SCRATCH") ?? throw new InvalidOperationException("Private AXION_SCRATCH required.");
        run = Environment.GetEnvironmentVariable("AXION_RUN_ID") ?? throw new InvalidOperationException("AXION_RUN_ID required.");
        if (!Path.IsPathFullyQualified(Scratch) || !Directory.Exists(Scratch) ||
            File.GetUnixFileMode(Scratch) != (UnixFileMode.UserRead | UnixFileMode.UserWrite | UnixFileMode.UserExecute))
            throw new InvalidOperationException("Scratch must exist with mode 0700.");
        if (Environment.GetEnvironmentVariable("DOCKER_CONTEXT") != "default" ||
            Environment.GetEnvironmentVariable("DOCKER_CONFIG") != "/home/ray/.hermes/cache/scratch/docker-nocreds")
            throw new InvalidOperationException("Owned Docker context/config required.");
        password = Convert.ToHexString(RandomNumberGenerator.GetBytes(32));
        var secret = Path.Combine(Scratch, name + ".env");
        await using (var file = new FileStream(secret, new FileStreamOptions { Mode = FileMode.CreateNew, Access = FileAccess.Write,
            Share = FileShare.None, UnixCreateMode = UnixFileMode.UserRead | UnixFileMode.UserWrite }))
        {
            File.SetUnixFileMode(secret, UnixFileMode.UserRead | UnixFileMode.UserWrite);
            await using var writer = new StreamWriter(file);
            await writer.WriteLineAsync("POSTGRES_PASSWORD=" + password);
        }
        container = (await Docker("run", "-d", "--name", name, "--label", "axion.ampliacion.owner=t_9dc00486",
            "--label", "axion.ampliacion.run=" + run, "--memory", "512m", "--memory-swap", "768m", "--cpus", "1",
            "--pids-limit", "128", "--env-file", secret, "--tmpfs", "/var/lib/postgresql/data:rw,size=384m",
            "-p", "127.0.0.1::5432", "postgres:17-alpine")).Trim();
        port = int.Parse((await Docker("port", container, "5432/tcp")).Trim().Split(':')[^1]);
        var owner = (await Docker("inspect", "--format", "{{index .Config.Labels \"axion.ampliacion.owner\"}}", container)).Trim();
        if (owner != "t_9dc00486") throw new InvalidOperationException("Lab ownership mismatch.");
        await File.WriteAllTextAsync(Path.Combine(Scratch, name + ".json"), JsonSerializer.Serialize(new { container, name, port, run, owner, state = "running" }));
        using var deadline = new CancellationTokenSource(TimeSpan.FromSeconds(60));
        while (true)
        {
            try { await using var c = new NpgsqlConnection(Connection("postgres")); await c.OpenAsync(deadline.Token); break; }
            catch (NpgsqlException) when (!deadline.IsCancellationRequested) { await Task.Delay(100, deadline.Token); }
        }
    }

    public async Task<string> NewDatabase()
    {
        var db = "t1_" + Guid.NewGuid().ToString("N");
        await using var c = new NpgsqlConnection(Connection("postgres"));
        await c.ExecuteAsync($"CREATE DATABASE \"{db}\"");
        Assert.Equal(1, await c.ExecuteScalarAsync<int>("SELECT count(*) FROM pg_database WHERE datname=@db", new { db }));
        return Connection(db);
    }
    public static ApplicationDbContext App(string connection) => new(new DbContextOptionsBuilder<ApplicationDbContext>().UseNpgsql(connection).Options);
    public static AppIdentityDbContext Identity(string connection) => new(new DbContextOptionsBuilder<AppIdentityDbContext>().UseNpgsql(connection).Options);
    public async Task DisposeAsync()
    {
        if (container is null) return;
        var owner = (await Docker("inspect", "--format", "{{index .Config.Labels \"axion.ampliacion.owner\"}}", container)).Trim();
        var actualRun = (await Docker("inspect", "--format", "{{index .Config.Labels \"axion.ampliacion.run\"}}", container)).Trim();
        if (owner != "t_9dc00486" || actualRun != run) throw new InvalidOperationException("Refuse foreign cleanup.");
        await Docker("stop", "--time", "5", container);
        Assert.Equal("false", (await Docker("inspect", "--format", "{{.State.Running}}", container)).Trim());
        await File.WriteAllTextAsync(Path.Combine(Scratch, name + ".exit.json"), JsonSerializer.Serialize(new { container, name, run, state = "exited" }));
        // Retained stopped for exact readback, no volume and no process survives.
    }
    private static async Task<string> Docker(params string[] args)
    {
        var info = new ProcessStartInfo("docker") { RedirectStandardOutput = true, RedirectStandardError = true };
        foreach (var arg in args) info.ArgumentList.Add(arg);
        using var p = Process.Start(info) ?? throw new InvalidOperationException("Docker start failed.");
        var output = p.StandardOutput.ReadToEndAsync(); var error = p.StandardError.ReadToEndAsync();
        await p.WaitForExitAsync(); await error;
        if (p.ExitCode != 0) throw new InvalidOperationException("Owned Docker operation failed: " + p.ExitCode);
        return await output;
    }
}