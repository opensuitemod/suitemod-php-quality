<?php

declare(strict_types=1);

use PhpParser\Node;
use PhpParser\Node\Expr;
use PhpParser\Node\Stmt;
use PhpParser\NodeFinder;
use PhpParser\NodeTraverser;
use PhpParser\NodeVisitor\NameResolver;
use PhpParser\NodeVisitorAbstract;
use PhpParser\ParserFactory;

// Load only the explicitly supplied tool installation. Never include project PHP.
$parserRoot = $_SERVER['argv'][1] ?? throw new RuntimeException('Missing parser path');
spl_autoload_register(static function (string $class) use ($parserRoot): void {
    if (str_starts_with($class, 'PhpParser\\')) {
        require $parserRoot . '/lib/' . str_replace('\\', '/', $class) . '.php';
    }
});

final class RenameLocals extends NodeVisitorAbstract
{
    private array $names = [];

    public function enterNode(Node $node): null
    {
        if ($node instanceof Expr\Variable && is_string($node->name)
            && !in_array($node->name, ['this', 'GLOBALS'], true) && !str_starts_with($node->name, '_')) {
            $node->name = $this->names[$node->name] ??= 'v' . count($this->names);
        }
        return null;
    }
}

function isTest(Stmt\ClassMethod $method): bool
{
    if (!$method->isPublic() || $method->stmts === null) {
        return false;
    }
    if (str_starts_with($method->name->name, 'test')) {
        return true;
    }
    foreach ($method->attrGroups as $group) {
        foreach ($group->attrs as $attr) {
            if ($attr->name->toString() === 'PHPUnit\\Framework\\Attributes\\Test') {
                return true;
            }
        }
    }
    return false;
}

function trivial(Expr\CallLike $call, string $name): bool
{
    $assert = ($call instanceof Expr\MethodCall && $call->var instanceof Expr\Variable
            && $call->var->name === 'this')
        || ($call instanceof Expr\StaticCall && $call->class instanceof Node\Name
            && in_array($call->class->toString(), ['self', 'static', 'PHPUnit\\Framework\\Assert'], true));
    if (!$assert || $call->isFirstClassCallable()) {
        return false;
    }
    $args = $call->getArgs();
    foreach ($args as $arg) {
        if ($arg->name || $arg->unpack) {
            return false;
        }
    }
    $a = $args[0]->value ?? null;
    $b = $args[1]->value ?? null;
    if (in_array($name, ['assertTrue', 'assertFalse', 'assertNull'], true)) {
        return $a instanceof Expr\ConstFetch && strtolower($a->name->toString()) === strtolower(substr($name, 6));
    }
    if (!in_array($name, ['assertSame', 'assertEquals'], true)) {
        return false;
    }
    if ($a instanceof Expr\Variable && is_string($a->name) && $b instanceof Expr\Variable) {
        return $a->name === $b->name;
    }
    return ($a instanceof Node\Scalar\String_ || $a instanceof Node\Scalar\Int_)
        && $b instanceof Node\Scalar && get_class($a) === get_class($b) && $a->value === $b->value;
}

function isReflection(Node $node): bool
{
    return $node instanceof Expr\New_ && $node->class instanceof Node\Name
        && in_array($node->class->toString(), ['ReflectionProperty', 'ReflectionMethod'], true);
}

function inspectMethod(Stmt\ClassMethod $method, NodeFinder $finder): array
{
    $mocks = 0;
    $issues = [];
    $body = $method->stmts;
    $references = [];
    $access = [];
    foreach ($finder->findInstanceOf($body, Expr\Assign::class) as $assign) {
        if ($assign->var instanceof Expr\Variable && is_string($assign->var->name)) {
            $references[$assign->var->name][$assign->getStartLine()] = isReflection($assign->expr);
        }
    }
    foreach ($finder->findInstanceOf($body, Expr\CallLike::class) as $call) {
        if (!($call instanceof Expr\MethodCall || $call instanceof Expr\StaticCall)
            || !$call->name instanceof Node\Identifier) {
            continue;
        }
        $name = $call->name->name;
        if ($call instanceof Expr\MethodCall && in_array($name, ['invoke', 'invokeArgs', 'getValue', 'setValue'], true)) {
            $reflected = isReflection($call->var);
            if ($call->var instanceof Expr\Variable && is_string($call->var->name)) {
                foreach ($references[$call->var->name] ?? [] as $line => $value) {
                    if ($line <= $call->getStartLine()) {
                        $reflected = $value;
                    }
                }
            }
            if ($reflected) {
                $access[] = $call->getStartLine();
            }
        }
        if (trivial($call, $name)) {
            $issues[] = ['trivial-assertion', $call->getStartLine(), "$name compares fixed or identical values"];
        }
        if (in_array($name, ['createMock', 'createStub', 'getMockBuilder', 'mock', 'partialMock'], true)) {
            ++$mocks;
        }
    }
    if ($access) {
        $issues[] = ['reflection-access', min($access), 'Review direct access via reflection (' . count($access) . ' calls)'];
    }
    if ($mocks >= 4) {
        $issues[] = ['many-doubles', $method->getStartLine(), "$mocks double factories in this test"];
    }

    // Compare within the same class. Keep literals, calls, argument order and provider attributes.
    $normalized = clone $method;
    (new NodeTraverser(new RenameLocals()))->traverse([$normalized]);
    $normalized->name = new Node\Identifier('test');
    $dumper = new PhpParser\NodeDumper();
    $setup = array_slice($normalized->stmts, 0, 3);
    $prefix = count($body) > 3 && !array_filter($setup, static fn ($s) =>
        !$s instanceof Stmt\Expression || !$s->expr instanceof Expr\Assign);
    return [
        'issues' => $issues,
        'body' => $body ? hash('sha256', $dumper->dump($normalized)) : null,
        'setup' => $prefix ? hash('sha256', $dumper->dump($setup)) : null,
    ];
}

$parser = (new ParserFactory())->createForNewestSupportedVersion();
$finder = new NodeFinder();
$tests = [];
foreach (json_decode(stream_get_contents(STDIN), true, flags: JSON_THROW_ON_ERROR) as $path) {
    try {
        $nodes = $parser->parse(file_get_contents($path));
        $nodes = (new NodeTraverser(new NameResolver()))->traverse($nodes);
        foreach ($finder->findInstanceOf($nodes, Stmt\Class_::class) as $class) {
            if ($class->isAnonymous() || $class->isAbstract()) {
                continue;
            }
            foreach ($class->getMethods() as $method) {
                if (isTest($method)) {
                    $tests[] = [
                        'class' => $class->namespacedName->toString(),
                        'method' => $method->name->name,
                        'location' => $path . ':' . $method->getStartLine(),
                    ] + inspectMethod($method, $finder);
                }
            }
        }
    } catch (Throwable $error) {
        fwrite(STDERR, $path . ': ' . $error->getMessage() . PHP_EOL);
        exit(1);
    }
}
echo json_encode($tests, JSON_THROW_ON_ERROR);
