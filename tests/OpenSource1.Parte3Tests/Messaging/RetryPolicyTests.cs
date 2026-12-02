/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using System.Text;
using OpenSource1.Application.Integration;
using OpenSource1.Infrastructure.Integration;
using RabbitMQ.Client;

namespace OpenSource1.Parte3Tests.Consumption;

public sealed class RetryPolicyTests
{
    private static BasicProperties Properties(object attempt, int queue, string reason = "expired") => new()
    {
        Headers = new Dictionary<string, object?>
        {
            [RetryPolicy.AttemptHeader] = attempt,
            ["x-death"] = new List<object>
            {
                new Dictionary<string, object?>
                {
                    ["queue"] = Encoding.UTF8.GetBytes(RabbitMqTopology.Queue + $".retry.{queue}"),
                    ["reason"] = Encoding.UTF8.GetBytes(reason), ["count"] = 1L
                }
            }
        }
    };

    [Theory]
    [InlineData(1)]
    [InlineData(2)]
    [InlineData(3)]
    public void Rabbit4_HistoriaDelUltimoSalto_NoRequiereMuertesDePublicacionesAnteriores(int attempt)
        => Assert.Equal(attempt, RetryPolicy.ReadAttempts(Properties(attempt, attempt)));

    [Theory]
    [InlineData(-1)]
    [InlineData(4)]
    [InlineData(100)]
    public void ContadorFueraDeRango_Rechazado(int attempt)
        => Assert.Throws<VentaEventInvalidException>(() => RetryPolicy.ReadAttempts(Properties(attempt, 1)));

    [Fact]
    public void ColaNoCorrespondeAlIntento_Rechazado()
        => Assert.Throws<VentaEventInvalidException>(() => RetryPolicy.ReadAttempts(Properties(3, 1)));

    [Fact]
    public void HistoriaSinExpiracion_Rechazada()
        => Assert.Throws<VentaEventInvalidException>(() => RetryPolicy.ReadAttempts(Properties(1, 1, "rejected")));

    [Fact]
    public void PrimeraEntregaSinCabeceras_EsIntentoCero()
        => Assert.Equal(0, RetryPolicy.ReadAttempts(new BasicProperties()));
}
