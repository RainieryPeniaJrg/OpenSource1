/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using Microsoft.EntityFrameworkCore.Infrastructure;
using Microsoft.Extensions.Logging.Abstractions;
using Moq;
using OpenSource1.Infrastructure.Data;

namespace OpenSource1.SmokeTests.Infrastructure;

public sealed class DatabaseMigrationExecutorTests
{
    [Fact]
    public void IsPendingModelChangesException_ReturnsTrue_ForExpectedMessage()
    {
        var exception = new InvalidOperationException(
            "An error was generated for warning 'Microsoft.EntityFrameworkCore.Migrations.PendingModelChangesWarning': pending changes.");

        Assert.True(DatabaseMigrationExecutor.IsPendingModelChangesException(exception));
    }

    [Fact]
    public void IsPendingModelChangesException_ReturnsFalse_ForOtherInvalidOperation()
    {
        var exception = new InvalidOperationException("Other failure");

        Assert.False(DatabaseMigrationExecutor.IsPendingModelChangesException(exception));
    }
}
