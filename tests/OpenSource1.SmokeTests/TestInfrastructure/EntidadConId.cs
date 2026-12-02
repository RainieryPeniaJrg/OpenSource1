/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using OpenSource1.Core.Abstractions;
using OpenSource1.Core.Entities;

namespace OpenSource1.SmokeTests.TestInfrastructure;

internal static class EntidadConId
{
    /// <summary>Fija el Id (setter protegido de <see cref="AggregateRoot{TKey}"/>) para simular filas semilla con Id fijo.</summary>
    public static T ConId<T>(this T entidad, Guid id) where T : BaseEntity
    {
        typeof(AggregateRoot<Guid>).GetProperty(nameof(AggregateRoot<Guid>.Id))!.SetValue(entidad, id);
        return entidad;
    }
}
