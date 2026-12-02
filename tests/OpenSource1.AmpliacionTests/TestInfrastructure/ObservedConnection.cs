/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using System.Data;
using System.Data.Common;
using System.Diagnostics.CodeAnalysis;
using OpenSource1.Application.Data;

namespace OpenSource1.AmpliacionTests.TestInfrastructure;

/// <summary>Test-only observation AFTER real DB execution; never substitutes SQL or transactions.</summary>
public sealed class ObservedConnection(DbConnection inner) : DbConnection
{
    public Func<string,Task>? AfterScalar;
    public Func<string,Task>? AfterNonQuery;
    [AllowNull] public override string ConnectionString { get=>inner.ConnectionString; set=>inner.ConnectionString=value; }
    public override string Database=>inner.Database;
    public override string DataSource=>inner.DataSource;
    public override string ServerVersion=>inner.ServerVersion;
    public override ConnectionState State=>inner.State;
    public override void ChangeDatabase(string databaseName)=>inner.ChangeDatabase(databaseName);
    public override void Open()=>inner.Open();
    public override Task OpenAsync(CancellationToken ct)=>inner.OpenAsync(ct);
    public override void Close()=>inner.Close();
    protected override DbTransaction BeginDbTransaction(IsolationLevel level)=>inner.BeginTransaction(level);
    protected override ValueTask<DbTransaction> BeginDbTransactionAsync(IsolationLevel level,CancellationToken ct)=>inner.BeginTransactionAsync(level,ct);
    protected override DbCommand CreateDbCommand()=>new ObservedCommand(inner.CreateCommand(),this);
    protected override void Dispose(bool disposing) { if(disposing) inner.Dispose(); base.Dispose(disposing); }
    public override ValueTask DisposeAsync()=>inner.DisposeAsync();
    private sealed class ObservedCommand(DbCommand command,ObservedConnection owner):DbCommand
    {
        [AllowNull] public override string CommandText {get=>command.CommandText;set=>command.CommandText=value;}
        public override int CommandTimeout {get=>command.CommandTimeout;set=>command.CommandTimeout=value;}
        public override CommandType CommandType {get=>command.CommandType;set=>command.CommandType=value;}
        public override bool DesignTimeVisible {get=>command.DesignTimeVisible;set=>command.DesignTimeVisible=value;}
        public override UpdateRowSource UpdatedRowSource {get=>command.UpdatedRowSource;set=>command.UpdatedRowSource=value;}
        protected override DbConnection? DbConnection {get=>owner;set {}}
        protected override DbTransaction? DbTransaction {get=>command.Transaction;set=>command.Transaction=value;}
        protected override DbParameterCollection DbParameterCollection=>command.Parameters;
        protected override DbParameter CreateDbParameter()=>command.CreateParameter();
        public override void Cancel()=>command.Cancel();
        public override void Prepare()=>command.Prepare();
        public override int ExecuteNonQuery()=>command.ExecuteNonQuery();
        public override object? ExecuteScalar()=>command.ExecuteScalar();
        protected override DbDataReader ExecuteDbDataReader(CommandBehavior behavior)=>command.ExecuteReader(behavior);
        public override async Task<int> ExecuteNonQueryAsync(CancellationToken ct)
        { var value=await command.ExecuteNonQueryAsync(ct); if(owner.AfterNonQuery is not null) await owner.AfterNonQuery(CommandText); return value; }
        public override async Task<object?> ExecuteScalarAsync(CancellationToken ct)
        { var value=await command.ExecuteScalarAsync(ct); if(owner.AfterScalar is not null) await owner.AfterScalar(CommandText); return value; }
        protected override Task<DbDataReader> ExecuteDbDataReaderAsync(CommandBehavior behavior,CancellationToken ct)=>command.ExecuteReaderAsync(behavior,ct);
        protected override void Dispose(bool disposing) {if(disposing) command.Dispose(); base.Dispose(disposing);}
        public override ValueTask DisposeAsync()=>command.DisposeAsync();
    }
}
public sealed class TestSession(DbConnection connection) : IDbSession
{
    public DbConnection Connection=>connection;
    public DbTransaction? CurrentTransaction { get;set; }
    public bool HayTransaccionActiva=>CurrentTransaction is not null;
    public Task EnsureOpenAsync(CancellationToken ct=default)=>connection.State==ConnectionState.Open?Task.CompletedTask:connection.OpenAsync(ct);
    public Task<IAsyncDisposable> BeginTransactionAsync(CancellationToken ct=default)=>throw new InvalidOperationException("Store must use explicit local isolation, not default session transaction.");
    public Task CommitAsync(CancellationToken ct=default)=>throw new InvalidOperationException("Store owns local commit.");
    public Task RollbackAsync(CancellationToken ct=default)=>throw new InvalidOperationException("Store owns local rollback.");
    public void Dispose()=>connection.Dispose();
    public ValueTask DisposeAsync()=>connection.DisposeAsync();
}
public sealed class FixedClock(DateTimeOffset now):TimeProvider
{
    public override DateTimeOffset GetUtcNow()=>now;
}
