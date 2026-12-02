/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using Microsoft.Extensions.Configuration;
using Npgsql;
using System.Buffers.Binary;
using System.Security.Cryptography;
using System.Text;

namespace OpenSource1.Infrastructure.Bootstrap;

/// <summary>Authenticated TCP provisioning. Never deletes a database or changes credentials.</summary>
public sealed class DatabaseProvisioner(IConfiguration configuration)
{
    public async Task EnsureAsync(bool createMissing, CancellationToken cancellationToken)
    {
        using var deadline = CancellationTokenSource.CreateLinkedTokenSource(cancellationToken);
        deadline.CancelAfter(TimeSpan.FromSeconds(60));
        var ct = deadline.Token;
        ct.ThrowIfCancellationRequested();
        foreach (var settings in Connections())
        {
            if (createMissing)
            {
                var admin = new NpgsqlConnectionStringBuilder(settings.ConnectionString) { Database = "postgres" };
                await using var connection = new NpgsqlConnection(admin.ConnectionString);
                await OpenTcpAsync(connection, ct);
                await using var exists = new NpgsqlCommand("SELECT EXISTS(SELECT 1 FROM pg_database WHERE datname=@name)", connection);
                exists.Parameters.AddWithValue("name", settings.Database!);
                if (!(bool)(await exists.ExecuteScalarAsync(ct))!)
                {
                    // CREATE DATABASE must run outside a transaction. Quote identifiers, never interpolate credentials.
                    var quoted = '"' + settings.Database!.Replace("\"", "\"\"") + '"';
                    await using var create = new NpgsqlCommand($"CREATE DATABASE {quoted} TEMPLATE template0 ENCODING 'UTF8'", connection);
                    try { await create.ExecuteNonQueryAsync(ct); }
                    catch (PostgresException ex) when (ex.SqlState == PostgresErrorCodes.DuplicateDatabase) { }
                }
            }
            await using var target = new NpgsqlConnection(settings.ConnectionString);
            await OpenTcpAsync(target, ct);
            await using var probe = new NpgsqlCommand("SELECT 1", target);
            await probe.ExecuteScalarAsync(ct);
        }
    }

    public async Task<T> ExclusiveAsync<T>(Func<CancellationToken, Task<T>> operation, CancellationToken cancellationToken)
    {
        using var deadline = CancellationTokenSource.CreateLinkedTokenSource(cancellationToken);
        deadline.CancelAfter(TimeSpan.FromMinutes(5));
        var ct = deadline.Token;
        ct.ThrowIfCancellationRequested();
        var settings = Connections();
        var key = BinaryPrimitives.ReadInt64BigEndian(SHA256.HashData(Encoding.UTF8.GetBytes(
            $"axion-bootstrap:{settings[0].Database}:{settings[1].Database}")));
        var admin = new NpgsqlConnectionStringBuilder(settings[0].ConnectionString) { Database = "postgres" };
        await using var connection = new NpgsqlConnection(admin.ConnectionString);
        await OpenTcpAsync(connection, ct);
        await using var acquire = new NpgsqlCommand("SELECT pg_try_advisory_lock(@key)", connection);
        acquire.Parameters.AddWithValue("key", key);
        while (!(bool)(await acquire.ExecuteScalarAsync(ct))!) await Task.Delay(100, ct);
        try { return await operation(ct); }
        finally
        {
            // Closing the physical connection also releases this session-level lock after failure.
            await using var release = new NpgsqlCommand("SELECT pg_advisory_unlock(@key)", connection) { CommandTimeout = 3 };
            release.Parameters.AddWithValue("key", key);
            await release.ExecuteScalarAsync(CancellationToken.None);
        }
    }

    private NpgsqlConnectionStringBuilder[] Connections()
    {
        var connections = new[] { "DefaultConnection", "IdentityConnection" }.Select(name =>
            new NpgsqlConnectionStringBuilder(configuration.GetConnectionString(name)
                ?? throw new InvalidOperationException($"Connection string '{name}' is required."))).ToArray();
        foreach (var value in connections)
        {
            if (string.IsNullOrWhiteSpace(value.Host)
                || value.Host.Split(',').Any(host => string.IsNullOrWhiteSpace(host)
                    || host.Trim().StartsWith('/') || host.Trim().StartsWith('@'))
                || string.IsNullOrWhiteSpace(value.Database))
                throw new InvalidOperationException("Bootstrap requires explicit TCP hosts and named databases, never a Unix socket.");
            value.Timeout = 3;
            value.CommandTimeout = 15;
            value.Pooling = false;
            value.IncludeErrorDetail = false;
            value.Enlist = false;
        }
        if (connections[0].Host != connections[1].Host || connections[0].Port != connections[1].Port
            || connections[0].Database == connections[1].Database)
            throw new InvalidOperationException("Application and Identity require distinct databases on the same PostgreSQL instance.");
        return connections;
    }

    private static async Task OpenTcpAsync(NpgsqlConnection connection, CancellationToken cancellationToken)
    {
        while (true)
        {
            cancellationToken.ThrowIfCancellationRequested();
            try { await connection.OpenAsync(cancellationToken); return; }
            catch (NpgsqlException error) when (error.IsTransient && !cancellationToken.IsCancellationRequested)
            {
                await Task.Delay(200, cancellationToken);
            }
        }
    }
}
