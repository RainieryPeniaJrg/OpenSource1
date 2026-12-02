/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Infrastructure;
using Microsoft.Extensions.Logging;
using Npgsql;

namespace OpenSource1.Infrastructure.Data;

public static class DatabaseMigrationExecutor
{
    public static async Task MigrateWithRecoveryAsync(
        DatabaseFacade database,
        bool recreateOnPendingModelChanges,
        ILogger logger,
        CancellationToken cancellationToken)
    {
        try
        {
            await database.MigrateAsync(cancellationToken);
        }
        catch (PostgresException ex) when (ex.SqlState == PostgresErrorCodes.InvalidPassword)
        {
            throw new InvalidOperationException(
                "PostgreSQL rejected the password of the connection string (28P01). With docker compose, POSTGRES_PASSWORD is only " +
                "applied when the postgres-data volume is created for the first time. Restore the matching POSTGRES_PASSWORD " +
                "through private configuration, or restore a verified backup to a new isolated instance. " +
                "Do not run 'docker compose down -v': it deletes all data and is not a credential recovery procedure.",
                ex);
        }
        catch (PostgresException ex) when (ex.SqlState == "42P04")
        {
            logger.LogWarning(ex, "PostgreSQL database already exists. Retrying migrations.");
            await database.MigrateAsync(cancellationToken);
        }
        catch (InvalidOperationException ex) when (IsPendingModelChangesException(ex))
        {
            logger.LogWarning(ex,
                "Pending EF model changes detected. Apply a reviewed additive migration; the database was preserved.");
            throw;
        }
    }

    public static bool IsPendingModelChangesException(Exception exception) =>
        exception is InvalidOperationException invalidOperationException
        && invalidOperationException.Message.Contains("PendingModelChangesWarning", StringComparison.OrdinalIgnoreCase);
}
