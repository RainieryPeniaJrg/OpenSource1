/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using OpenSource1.Core.Abstractions;

namespace OpenSource1.SmokeTests.Core.Abstractions;

public class ValueObjectTests
{
    private sealed class Codigo(string valor) : ValueObject
    {
        public string Valor { get; } = valor;
        protected override IEnumerable<object?> GetEqualityComponents() { yield return Valor; }
    }

    private sealed class Nombre(string valor) : ValueObject
    {
        public string Valor { get; } = valor;
        protected override IEnumerable<object?> GetEqualityComponents() { yield return Valor; }
    }

    [Fact]
    public void TiposDistintos_ConMismoComponente_NoSonIguales()
    {
        Assert.NotEqual<object>(new Codigo("KG"), new Nombre("KG"));
    }

    [Fact]
    public void MismoTipo_ConMismoComponente_SonIguales()
    {
        Assert.Equal(new Codigo("KG"), new Codigo("KG"));
    }

    [Fact]
    public void OperadorIgualdad_FuncionaConNulos()
    {
        Codigo? nulo = null;
        Assert.True(nulo == null);
        Assert.False(new Codigo("KG") == null);
    }

    [Fact]
    public void OperadorDesigualdad_FuncionaCorrectamente()
    {
        Assert.True(new Codigo("KG") != new Nombre("KG"));
        Assert.True(new Codigo("KG") != new Codigo("L"));
        Assert.False(new Codigo("KG") != new Codigo("KG"));
        Codigo? nulo = null;
        Assert.True(nulo != new Codigo("KG"));
        Assert.False(nulo != null);
    }

    [Fact]
    public void IgualesValoresGeneranMismoHashCode()
    {
        var vo1 = new Codigo("KG");
        var vo2 = new Codigo("KG");

        Assert.Equal(vo1.GetHashCode(), vo2.GetHashCode());
    }

    [Fact]
    public void ValueObjectFuncionaComoClaveEnDictionary()
    {
        var dict = new Dictionary<Codigo, string>
        {
            { new Codigo("KG"), "Kilogramo" }
        };

        Assert.True(dict.ContainsKey(new Codigo("KG")));
        Assert.Equal("Kilogramo", dict[new Codigo("KG")]);
    }
}
