/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using Dapper;
using Npgsql;
using OpenSource1.Parte3Tests.TestInfrastructure;

namespace OpenSource1.Parte3Tests.Consumption;

[Collection(Parte3Collection.Name)]
public sealed class LabRetentionTests(Parte3Fixture fixture)
{
    [Fact]
    public async Task DisposeLab_EliminaSoloSusDosBases_ConservaOtroLab()
    {
        var first = new Parte3Database(fixture);
        await using var second = new Parte3Database(fixture);
        await first.MigrateAsync(); await second.MigrateAsync();
        var ownApp = new NpgsqlConnectionStringBuilder(first.AppConnection).Database!;
        var ownIdentity = new NpgsqlConnectionStringBuilder(first.IdentityConnection).Database!;
        var other = new NpgsqlConnectionStringBuilder(second.AppConnection).Database!;
        await first.DisposeAsync();
        await using var admin = new NpgsqlConnection(fixture.AdminConnectionString);
        var names = (await admin.QueryAsync<string>("SELECT datname FROM pg_database")).ToHashSet();
        Assert.DoesNotContain(ownApp, names);
        Assert.DoesNotContain(ownIdentity, names);
        Assert.Contains(other, names);
        Assert.Contains("postgres", names);
        await first.DisposeAsync(); // Cleanup remains idempotent.
    }
}
