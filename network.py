import random
import copy
import math

class NeuralLayer:
    def __init__(self, input_count, output_count):
        self.inputs = [0.0] * input_count
        self.outputs = [0.0] * output_count
        # 가중치: (입력 + 1) * 출력 (바이이어스 노드 포함)
        self.weights = [[random.uniform(-1, 1) for _ in range(output_count)] for _ in range(input_count + 1)]

    def process_inputs(self, inputs):
        self.inputs = inputs
        outputs = [0.0] * len(self.outputs)
        
        for i in range(len(self.outputs)):
            # 가중합 계산 (Bias 포함)
            sum_val = self.weights[-1][i] # 마지막 행을 바이아스로 사용
            for j in range(len(inputs)):
                sum_val += inputs[j] * self.weights[j][i]
            
            # 활성화 함수 적용 (Tanh)
            outputs[i] = math.tanh(sum_val)
            
        self.outputs = outputs
        return outputs

    def deep_copy(self):
        new_layer = NeuralLayer(len(self.inputs), len(self.outputs))
        new_layer.weights = [row[:] for row in self.weights]
        return new_layer

class NeuralNetwork:
    def __init__(self, topology):
        self.topology = topology
        self.layers = []
        
        # 전체 가중치 개수 계산 및 레이어 초기화
        self.weight_count = 0
        for i in range(len(topology) - 1):
            self.weight_count += (topology[i] + 1) * topology[i+1]
            self.layers.append(NeuralLayer(topology[i], topology[i+1]))

    def process_inputs(self, inputs):
        if len(inputs) != self.topology[0]:
            raise ValueError("입력 데이터의 크기가 신경망 입력층과 일치하지 않습니다.")
            
        outputs = inputs
        for layer in self.layers:
            outputs = layer.process_inputs(outputs)
            
        return outputs

    def deep_copy(self):
        new_net = NeuralNetwork(self.topology)
        for i in range(len(self.layers)):
            new_net.layers[i] = self.layers[i].deep_copy()
        return new_net

    @staticmethod
    def crossover(parent1, parent2, swap_chance=0.6):
        """두 부모의 유전자를 섞어 새로운 자식 신경망 생성 (Complete Crossover)"""
        offspring = parent1.deep_copy()
        for i in range(len(offspring.layers)):
            layer_off = offspring.layers[i]
            layer_p2 = parent2.layers[i]
            
            for j in range(len(layer_off.weights)):
                for k in range(len(layer_off.weights[j])):
                    if random.random() < swap_chance:
                        layer_off.weights[j][k] = layer_p2.weights[j][k]
        return offspring

    @staticmethod
    def mutate(network, amount=2.0, prob=0.3):
        """가산적 변이 (Additive Mutation)"""
        for layer in network.layers:
            for i in range(len(layer.weights)):
                for j in range(len(layer.weights[i])):
                    if random.random() < prob:
                        layer.weights[i][j] += random.uniform(-amount, amount)

    @staticmethod
    def heuristic_init(network):
        """초기 가이드라인 주입"""
        first_layer = network.layers[0]
        # 입력: [L3, L2, L1, Center, R1, R2, R3] (7개)
        # 왼쪽 센서들
        for i in range(3):
            first_layer.weights[i][1] = -0.8 
            first_layer.weights[i][2] = 0.8  
            
        # 오른쪽 센서들
        for i in range(4, 7):
            first_layer.weights[i][1] = 0.8  
            first_layer.weights[i][2] = -0.8 
            
        # 정면 센서
        first_layer.weights[3][0] = 0.5 
