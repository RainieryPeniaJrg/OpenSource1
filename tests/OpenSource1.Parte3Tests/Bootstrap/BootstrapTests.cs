/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Migrations;
using Microsoft.Extensions.Logging.Abstractions;
using OpenSource1.Infrastructure.Data;
using OpenSource1.Parte3Tests.TestInfrastructure;
using Npgsql;

namespace OpenSource1.Parte3Tests.Bootstrap;

[Collection(Parte3Collection.Name)]
public sealed class BootstrapTests(Parte3Fixture fixture)
{
    [Fact]
    public void ModeloPendiente_NuncaBorraBasePorDefecto()
    {
        Assert.False(new DatabaseOptions().RecreateOnPendingModelChangesInDevelopment);
    }

    [Fact]
    public async Task PasswordIncorrecta_ConservaDatosYNoSugiereBorradoPorDefecto()
    {
        await using var connection = new NpgsqlConnection(fixture.AppConnectionString);
        await connection.OpenAsync();
        await using (var create = new NpgsqlCommand("CREATE TABLE IF NOT EXISTS bootstrap_sentinel(value text); INSERT INTO bootstrap_sentinel VALUES ('preserve')", connection))
            await create.ExecuteNonQueryAsync();
        var wrong = new NpgsqlConnectionStringBuilder(fixture.AppConnectionString) { Password = "wrong-synthetic-test-value" };
        await using var context = new DbContext(new DbContextOptionsBuilder().UseNpgsql(wrong.ConnectionString).Options);
        var error = await Assert.ThrowsAsync<InvalidOperationException>(() => DatabaseMigrationExecutor.MigrateWithRecoveryAsync(
            context.Database, false, NullLogger.Instance, CancellationToken.None));
        Assert.Contains("Do not run", error.Message);
        Assert.DoesNotContain("wrong-synthetic-test-value", error.ToString());
        await using var read = new NpgsqlCommand("SELECT count(*) FROM bootstrap_sentinel WHERE value='preserve'", connection);
        Assert.True((long)(await read.ExecuteScalarAsync())! > 0);
    }

    [Fact]
    public async Task ModeloPendiente_NuncaBorraBaseAunqueLaOpcionHeredadaSeaTrue()
    {
        await using (var connection = new NpgsqlConnection(fixture.AppConnectionString))
        {
            await connection.OpenAsync();
            await using var command = new NpgsqlCommand("CREATE TABLE IF NOT EXISTS model_sentinel(value text); INSERT INTO model_sentinel VALUES ('keep')", connection);
            await command.ExecuteNonQueryAsync();
        }
        await using var context = new DbContext(new DbContextOptionsBuilder()
            .UseNpgsql(fixture.AppConnectionString).ReplaceService<IMigrator, PendingMigrator>().Options);
        await Assert.ThrowsAsync<InvalidOperationException>(() => DatabaseMigrationExecutor.MigrateWithRecoveryAsync(
            context.Database, true, NullLogger.Instance, CancellationToken.None));
        await using var verify = new NpgsqlConnection(fixture.AppConnectionString);
        await verify.OpenAsync();
        await using var read = new NpgsqlCommand("SELECT count(*) FROM model_sentinel WHERE value='keep'", verify);
        Assert.True((long)(await read.ExecuteScalarAsync())! > 0);
    }

    // Replace only the external migration attempt. Database deletion and real PostgreSQL are not mocked.
    public sealed class PendingMigrator : IMigrator
    {
        public void Migrate(string? targetMigration = null) => throw new InvalidOperationException("PendingModelChangesWarning");
        public Task MigrateAsync(string? targetMigration = null, CancellationToken cancellationToken = default) =>
            Task.FromException(new InvalidOperationException("PendingModelChangesWarning"));
        public string GenerateScript(string? fromMigration = null, string? toMigration = null,
            MigrationsSqlGenerationOptions options = MigrationsSqlGenerationOptions.Default) => throw new NotSupportedException();
        public bool HasPendingModelChanges() => true;
    }
}
